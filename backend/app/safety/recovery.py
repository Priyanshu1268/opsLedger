import time
from typing import Any, Callable
from sqlalchemy.orm import Session

from app.config import MAX_RETRY_ATTEMPTS, RETRY_BASE_DELAY_SEC
from app.database.models import AppSetting, Order, Refund, Shipment
from app.services.audit import log_audit_event


def _get_retry_config(db: Session, max_retries: int | None, base_delay_sec: float | None) -> tuple[int, float]:
    r_max = max_retries
    r_delay = base_delay_sec
    if r_max is None:
        row = db.query(AppSetting).filter(AppSetting.key == "max_retry_attempts").first()
        r_max = int(row.value) if row and row.value.isdigit() else MAX_RETRY_ATTEMPTS
    if r_delay is None:
        row = db.query(AppSetting).filter(AppSetting.key == "retry_base_delay_ms").first()
        r_delay = (int(row.value) / 1000.0) if row and row.value.isdigit() else RETRY_BASE_DELAY_SEC
    return max(1, min(r_max, 5)), max(0.01, min(r_delay, 2.0))


class TransientServiceError(RuntimeError):
    """Simulates a transient HTTP 503 Service Unavailable failure."""


class RefundGatewayTimeoutError(TimeoutError):
    """Simulates a refund payment gateway timeout after shipment cancellation."""


def run_with_retry(
    fn: Callable[[int], Any],
    max_retries: int = MAX_RETRY_ATTEMPTS,
    base_delay_sec: float = RETRY_BASE_DELAY_SEC,
) -> tuple[bool, Any, list[dict]]:
    """
    Execute a callable with bounded retries and exponential backoff.
    Returns (success, result_or_error, attempt_logs).
    """
    attempt_logs: list[dict] = []
    last_err: Exception | None = None

    for attempt in range(1, max_retries + 1):
        started = time.perf_counter()
        try:
            result = fn(attempt)
            elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
            attempt_logs.append({
                "attempt": attempt,
                "outcome": "OK",
                "status_code": 200,
                "delay_sec": 0.0,
                "elapsed_ms": elapsed_ms,
            })
            return True, result, attempt_logs
        except Exception as exc:
            last_err = exc
            delay = round(base_delay_sec * (2 ** (attempt - 1)), 3) if attempt < max_retries else 0.0
            elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
            attempt_logs.append({
                "attempt": attempt,
                "outcome": type(exc).__name__,
                "error": str(exc),
                "status_code": 503 if isinstance(exc, TransientServiceError) else 504,
                "delay_sec": delay,
                "elapsed_ms": elapsed_ms,
            })
            if attempt < max_retries and delay > 0:
                time.sleep(delay)

    return False, str(last_err), attempt_logs


def simulate_chaos_outcome(order_id: str, chaos_mode: bool, attempt: int) -> str:
    """
    Deterministic Chaos Mode simulator for the two fixed assignment test orders:
    - ORD-CHAOS-503: returns TEMP_503 on attempts 1 & 2, succeeds (OK) on attempt 3
    - ORD-CHAOS-PARTIAL: cancels shipment, then times out on refund gateway every attempt
    """
    if not chaos_mode:
        return "OK"
    if order_id == "ORD-CHAOS-503":
        return "TEMP_503" if attempt < 3 else "OK"
    if order_id == "ORD-CHAOS-PARTIAL":
        return "REFUND_TIMEOUT"
    return "OK"


def execute_chaos_503_scenario(
    order_id: str,
    db: Session,
    max_retries: int | None = None,
    base_delay_sec: float | None = None,
) -> dict:
    """
    REAL Chaos Scenario A:
    Fetches the order via a backend operation that throws TransientServiceError (503)
    on attempts 1 and 2, backs off exponentially, and succeeds on attempt 3.
    """
    r_max, r_delay = _get_retry_config(db, max_retries, base_delay_sec)

    def _fetch_attempt(attempt: int):
        outcome = simulate_chaos_outcome(order_id, True, attempt)
        if outcome == "TEMP_503":
            raise TransientServiceError("HTTP 503 Service Unavailable — order service temporarily overloaded.")
        order = db.query(Order).filter(Order.order_id == order_id).first()
        if not order:
            raise ValueError(f"Order {order_id} missing from database.")
        return {
            "order_id": order.order_id,
            "status": order.status,
            "total_amount_paise": order.total_amount_paise,
        }

    ok, result, logs = run_with_retry(_fetch_attempt, max_retries=r_max, base_delay_sec=r_delay)
    log_audit_event(
        db,
        event_type="CHAOS_EVENT",
        entity_type="order",
        entity_id=order_id,
        severity="warning" if ok else "error",
        actor="chaos-engine",
        details={"scenario": "SCENARIO_A_503", "recovered": ok, "attempts": logs},
        commit=True,
    )
    return {
        "scenario": "SCENARIO_A_503",
        "order_id": order_id,
        "recovered": ok,
        "attempts_used": len(logs),
        "attempts": logs,
        "result": result,
        "escalated": not ok,
    }


def execute_chaos_partial_failure_scenario(
    order_id: str,
    db: Session,
    max_retries: int | None = None,
    base_delay_sec: float | None = None,
) -> dict:
    """
    REAL Chaos Scenario B:
    1. Cancels the shipment in the real database (committed).
    2. Attempts refund execution — gateway times out on all retries.
    3. Recovery inspects actual DB refund state (MUST NOT issue a duplicate refund).
    4. Compensates shipment status back to original ('pending') and logs audit escalation.
    """
    r_max, r_delay = _get_retry_config(db, max_retries, base_delay_sec)
    order = db.query(Order).filter(Order.order_id == order_id).first()
    shipment = db.query(Shipment).filter(Shipment.order_id == order_id).first()
    if not order or not shipment:
        return {
            "scenario": "SCENARIO_B_PARTIAL_TIMEOUT",
            "order_id": order_id,
            "recovered": False,
            "escalated": True,
            "error": "FIXTURE_NOT_FOUND",
        }

    original_ship_status = shipment.status
    # Step 1: Shipment cancellation succeeds in real DB
    shipment.status = "cancelled"
    db.commit()

    # Step 2: Refund gateway times out with bounded retries
    def _refund_attempt(attempt: int):
        outcome = simulate_chaos_outcome(order_id, True, attempt)
        if outcome == "REFUND_TIMEOUT":
            raise RefundGatewayTimeoutError("HTTP 504 Gateway Timeout — payment processor did not respond.")
        return {"status": "ok"}

    ok, err, logs = run_with_retry(_refund_attempt, max_retries=r_max, base_delay_sec=r_delay)

    # Step 3: Reconciliation — verify ACTUAL refund state in DB (never blindly retry!)
    existing_refund = (
        db.query(Refund)
        .filter(
            Refund.order_id == order_id,
            Refund.status.in_(["pending", "approved", "processing", "completed"]),
        )
        .first()
    )

    compensated = False
    if not ok and not existing_refund:
        # Step 4: Compensate shipment back to original status (SH-02)
        shipment.status = original_ship_status
        compensated = True
        db.commit()

    final_ship_status = shipment.status
    log_audit_event(
        db,
        event_type="CHAOS_EVENT",
        entity_type="order",
        entity_id=order_id,
        severity="error",
        actor="chaos-engine",
        details={
            "scenario": "SCENARIO_B_PARTIAL_TIMEOUT",
            "shipment_cancelled_then_compensated": compensated,
            "original_shipment_status": original_ship_status,
            "final_shipment_status": final_ship_status,
            "existing_refund_found": bool(existing_refund),
            "refund_created": False,
            "attempts": logs,
            "error": err,
        },
        commit=True,
    )

    return {
        "scenario": "SCENARIO_B_PARTIAL_TIMEOUT",
        "order_id": order_id,
        "shipment_initially_cancelled": True,
        "shipment_compensated": compensated,
        "original_shipment_status": original_ship_status,
        "final_shipment_status": final_ship_status,
        "existing_refund_verified": bool(existing_refund),
        "duplicate_refund_prevented": True,
        "refund_created": False,
        "attempts_used": len(logs),
        "attempts": logs,
        "escalated": True,
        "error": err,
    }
