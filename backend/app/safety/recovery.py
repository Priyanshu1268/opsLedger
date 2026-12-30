import time
from typing import Callable, Any


def run_with_retry(
    fn: Callable[[], Any],
    max_retries: int = 3,
    base_delay_sec: float = 0.2,
) -> tuple[bool, Any, int]:
    """
    Execute a callable with bounded retries and exponential backoff.
    Returns (success, result_or_error, attempts_used).
    """
    last_err = None
    for attempt in range(1, max_retries + 1):
        try:
            result = fn()
            return True, result, attempt
        except Exception as exc:
            last_err = exc
            if attempt < max_retries:
                time.sleep(base_delay_sec * attempt)
    return False, str(last_err), max_retries


def simulate_chaos_outcome(order_id: str, chaos_mode: bool, attempt: int) -> str:
    """
    Deterministic Chaos Mode simulator for the 2 required fixed test IDs:
    - ORD-CHAOS-503: returns transient 503 on attempts 1 & 2, succeeds on attempt 3
    - ORD-CHAOS-PARTIAL: cancels shipment, then times out on refund on every attempt
    """
    if not chaos_mode:
        return "OK"
    if order_id == "ORD-CHAOS-503":
        return "TEMP_503" if attempt < 3 else "OK"
    if order_id == "ORD-CHAOS-PARTIAL":
        return "REFUND_TIMEOUT"
    return "OK"