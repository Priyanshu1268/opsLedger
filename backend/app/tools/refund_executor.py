import uuid
from datetime import datetime, timezone
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import ApprovalRequest, Order, Refund, Shipment
from app.services.audit import log_audit_event
from app.tools.eligibility import check_refund_eligibility


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_approval_request(
    order_id: str,
    amount_paise: int,
    restocking_fee_paise: int,
    shipping_refund_paise: int,
    reason: str,
    applicable_policy: str,
    required_approval_level: str,
    idempotency_key: str,
    db: Session,
    session_id: str | None = None,
    action_type: str = "refund",
) -> ApprovalRequest:
    existing = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.idempotency_key == idempotency_key)
        .first()
    )
    if existing:
        return existing

    req = ApprovalRequest(
        approval_id=f"APR-{uuid.uuid4().hex[:8].upper()}",
        session_id=session_id,
        order_id=order_id.upper(),
        action_type=action_type,
        amount_paise=amount_paise,
        restocking_fee_paise=restocking_fee_paise,
        shipping_refund_paise=shipping_refund_paise,
        reason=reason,
        applicable_policy=applicable_policy,
        required_approval_level=required_approval_level,
        idempotency_key=idempotency_key,
        status="PENDING",
    )
    db.add(req)
    log_audit_event(
        db,
        event_type="APPROVAL_CREATED",
        entity_type="approval",
        entity_id=req.approval_id,
        actor="ai-agent",
        severity="info",
        details={
            "order_id": req.order_id,
            "action_type": action_type,
            "amount_rupees": round(amount_paise / 100, 2),
            "required_approval_level": required_approval_level,
            "idempotency_key": idempotency_key,
        },
    )
    db.commit()
    db.refresh(req)
    return req


def execute_refund(
    order_id: str,
    amount_paise: int,
    approval_confirmed: bool,
    idempotency_key: str,
    db: Session,
    approval_id: str | None = None,
    actor: str = "ops-user",
    reason: str = "Approved customer refund",
    enforce_eligibility: bool = True,
) -> dict:
    """
    Safe transactional refund executor.
    Enforces:
    1. Explicit human approval (and server-side ApprovalRequest state check when approval_id given)
    2. Unique idempotency key lookup (safe replay)
    3. Backend eligibility & amount validation (even if frontend is bypassed)
    4. Database-level partial unique index preventing duplicate active/completed refunds per order
    5. Atomic update of refund, approval status, order payment_status, and audit log
    """
    cleaned_order_id = (order_id or "").strip().upper()
    cleaned_key = (idempotency_key or "").strip()

    # 1. Mandatory human approval
    if not approval_confirmed:
        log_audit_event(
            db,
            event_type="REFUND_FAILED",
            entity_type="order",
            entity_id=cleaned_order_id,
            severity="warning",
            actor=actor,
            details={"error": "APPROVAL_REQUIRED"},
            commit=True,
        )
        return {
            "success": False,
            "error": "APPROVAL_REQUIRED",
            "message": "Explicit human approval is required before executing any refund.",
        }

    if not cleaned_key:
        return {"success": False, "error": "INVALID_IDEMPOTENCY_KEY", "message": "Idempotency key is required."}

    if amount_paise <= 0:
        return {"success": False, "error": "INVALID_REFUND_AMOUNT", "message": "Refund amount must be positive."}

    try:
        # 2. Check idempotency key FIRST (safe idempotent replay)
        previous_request = (
            db.query(Refund).filter(Refund.idempotency_key == cleaned_key).first()
        )
        if previous_request:
            log_audit_event(
                db,
                event_type="IDEMPOTENCY_CONFLICT",
                entity_type="refund",
                entity_id=previous_request.refund_id,
                severity="info",
                actor=actor,
                details={"order_id": cleaned_order_id, "idempotency_key": cleaned_key, "replayed": True},
                commit=True,
            )
            return {
                "success": True,
                "message": "Idempotent replay: request was already processed safely without duplicating the refund.",
                "refund_id": previous_request.refund_id,
                "order_id": previous_request.order_id,
                "amount_paise": previous_request.amount_paise,
                "amount_rupees": round(previous_request.amount_paise / 100, 2),
                "transaction_ref": previous_request.transaction_ref,
                "status": previous_request.status,
                "duplicate_request": True,
            }

        # 3. Validate order exists
        order = db.query(Order).filter(Order.order_id == cleaned_order_id).first()
        if not order:
            return {"success": False, "error": "ORDER_NOT_FOUND", "message": f"Order {cleaned_order_id} not found."}

        # 4. Validate server-side ApprovalRequest state if provided
        approval_rec = None
        if approval_id:
            approval_rec = (
                db.query(ApprovalRequest)
                .filter(ApprovalRequest.approval_id == approval_id)
                .first()
            )
            if not approval_rec:
                return {"success": False, "error": "APPROVAL_NOT_FOUND", "message": f"Approval {approval_id} not found."}
            if approval_rec.status == "REJECTED":
                return {"success": False, "error": "APPROVAL_REJECTED", "message": "This approval request was rejected."}
            if approval_rec.status == "EXECUTED":
                return {
                    "success": False,
                    "error": "APPROVAL_ALREADY_EXECUTED",
                    "refund_id": approval_rec.refund_id,
                    "message": "This approval request has already been executed.",
                }
            if approval_rec.order_id != cleaned_order_id:
                return {"success": False, "error": "APPROVAL_ORDER_MISMATCH", "message": "Approval does not match order."}

        # 5. Prevent duplicate refund for same order
        existing_refund = (
            db.query(Refund)
            .filter(
                Refund.order_id == cleaned_order_id,
                Refund.status.in_(["pending", "approved", "processing", "completed"]),
            )
            .first()
        )
        if existing_refund:
            if approval_rec:
                approval_rec.status = "FAILED"
                approval_rec.decided_by = actor
                approval_rec.decided_at = _utcnow()
            log_audit_event(
                db,
                event_type="DUPLICATE_REFUND_BLOCKED",
                entity_type="order",
                entity_id=cleaned_order_id,
                severity="warning",
                actor=actor,
                details={
                    "existing_refund_id": existing_refund.refund_id,
                    "attempted_key": cleaned_key,
                },
                commit=True,
            )
            return {
                "success": False,
                "error": "DUPLICATE_REFUND",
                "existing_refund_id": existing_refund.refund_id,
                "message": f"Order {cleaned_order_id} already has a {existing_refund.status} refund ({existing_refund.refund_id}).",
            }

        # 6. Backend policy & amount validation (safe even if frontend is bypassed)
        restocking_fee_paise = 0
        shipping_refund_paise = 0
        action_type = "refund"
        if enforce_eligibility:
            elig = check_refund_eligibility(cleaned_order_id, db)
            if not elig.get("eligible", False):
                if approval_rec:
                    approval_rec.status = "FAILED"
                    approval_rec.decided_by = actor
                    approval_rec.decided_at = _utcnow()
                log_audit_event(
                    db,
                    event_type="REFUND_FAILED",
                    entity_type="order",
                    entity_id=cleaned_order_id,
                    severity="warning",
                    actor=actor,
                    details={"error": "INELIGIBLE_ORDER", "reason": elig.get("reason")},
                    commit=True,
                )
                return {
                    "success": False,
                    "error": "INELIGIBLE_ORDER",
                    "message": elig.get("reason", "Order is not eligible for refund."),
                    "eligibility": elig,
                }
            # Enforce exact backend-computed ceiling
            expected_amount = elig["refund_amount_paise"]
            restocking_fee_paise = elig.get("restocking_fee_paise", 0)
            shipping_refund_paise = elig.get("shipping_refund_paise", 0)
            action_type = elig.get("action_type", "refund")
            if amount_paise > expected_amount:
                log_audit_event(
                    db,
                    event_type="REFUND_FAILED",
                    entity_type="order",
                    entity_id=cleaned_order_id,
                    severity="warning",
                    actor=actor,
                    details={
                        "error": "AMOUNT_EXCEEDS_ELIGIBLE",
                        "requested_paise": amount_paise,
                        "eligible_paise": expected_amount,
                    },
                    commit=True,
                )
                return {
                    "success": False,
                    "error": "REFUND_EXCEEDS_ELIGIBLE_AMOUNT",
                    "message": (
                        f"Requested ₹{amount_paise / 100:,.2f} exceeds policy-eligible refund "
                        f"amount of ₹{expected_amount / 100:,.2f}."
                    ),
                    "eligible_amount_paise": expected_amount,
                }
        else:
            if amount_paise > order.total_amount_paise + order.shipping_fee_paise:
                return {
                    "success": False,
                    "error": "REFUND_EXCEEDS_ORDER_AMOUNT",
                    "message": "Refund amount exceeds order total plus shipping.",
                }

        # 7. Create refund record atomically
        txn_ref = f"TXN-{uuid.uuid4().hex[:10].upper()}"
        refund_id = f"REF-{uuid.uuid4().hex[:8].upper()}"

        refund = Refund(
            refund_id=refund_id,
            order_id=cleaned_order_id,
            amount_paise=amount_paise,
            restocking_fee_paise=restocking_fee_paise,
            shipping_refund_paise=shipping_refund_paise,
            reason=reason,
            status="completed",
            transaction_ref=txn_ref,
            idempotency_key=cleaned_key,
            approval_id=approval_rec.approval_id if approval_rec else approval_id,
        )
        db.add(refund)

        order.payment_status = "refunded"
        if action_type == "cancel_and_refund" or order.status in ("pending", "processing"):
            order.status = "cancelled"
            shipment = db.query(Shipment).filter(Shipment.order_id == cleaned_order_id).first()
            if shipment and shipment.status == "pending":
                shipment.status = "cancelled"

        if approval_rec:
            approval_rec.status = "EXECUTED"
            approval_rec.decided_by = actor
            approval_rec.decided_at = approval_rec.decided_at or _utcnow()
            approval_rec.executed_at = _utcnow()
            approval_rec.refund_id = refund_id

        log_audit_event(
            db,
            event_type="REFUND_EXECUTED",
            entity_type="refund",
            entity_id=refund_id,
            severity="info",
            actor=actor,
            details={
                "order_id": cleaned_order_id,
                "amount_paise": amount_paise,
                "amount_rupees": round(amount_paise / 100, 2),
                "restocking_fee_paise": restocking_fee_paise,
                "shipping_refund_paise": shipping_refund_paise,
                "transaction_ref": txn_ref,
                "idempotency_key": cleaned_key,
                "approval_id": approval_rec.approval_id if approval_rec else approval_id,
            },
        )

        db.commit()
        db.refresh(refund)

        return {
            "success": True,
            "message": "Refund executed safely and recorded in the ledger.",
            "refund_id": refund.refund_id,
            "order_id": refund.order_id,
            "amount_paise": refund.amount_paise,
            "amount_rupees": round(refund.amount_paise / 100, 2),
            "restocking_fee_paise": refund.restocking_fee_paise,
            "shipping_refund_paise": refund.shipping_refund_paise,
            "transaction_ref": refund.transaction_ref,
            "idempotency_key": refund.idempotency_key,
            "status": refund.status,
            "duplicate_request": False,
        }

    except IntegrityError:
        db.rollback()
        log_audit_event(
            db,
            event_type="IDEMPOTENCY_CONFLICT",
            entity_type="order",
            entity_id=cleaned_order_id,
            severity="warning",
            actor=actor,
            details={"idempotency_key": cleaned_key, "reason": "DB unique constraint triggered"},
            commit=True,
        )
        return {
            "success": False,
            "error": "DUPLICATE_OR_CONCURRENT_REQUEST",
            "message": "Database constraint prevented a duplicate refund for this order.",
        }
    except Exception:
        db.rollback()
        raise
