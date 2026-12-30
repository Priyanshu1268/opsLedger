
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.database.models import Order, Refund


def execute_refund(
    order_id: str,
    amount_paise: int,
    approval_confirmed: bool,
    idempotency_key: str,
    db: Session
) -> dict:

    # 1. Human approval is mandatory.
    if not approval_confirmed:
        return {
            "success": False,
            "error": "APPROVAL_REQUIRED",
            "message": "Human approval is required."
        }

    if not idempotency_key or not idempotency_key.strip():
        return {
            "success": False,
            "error": "INVALID_IDEMPOTENCY_KEY"
        }

    if amount_paise <= 0:
        return {
            "success": False,
            "error": "INVALID_REFUND_AMOUNT"
        }

    try:
        # 2. Start a database transaction.
        order = db.query(Order).filter(
            Order.order_id == order_id
        ).with_for_update().first()

        if not order:
            return {
                "success": False,
                "error": "ORDER_NOT_FOUND"
            }

        # 3. Check whether this exact request already ran.
        previous_request = db.query(Refund).filter(
            Refund.idempotency_key == idempotency_key
        ).first()

        if previous_request:
            db.rollback()

            return {
                "success": True,
                "message": "Request already processed.",
                "refund_id": previous_request.refund_id,
                "status": previous_request.status,
                "duplicate_request": True
            }

        # 4. Prevent another refund for the same order.
        existing_refund = db.query(Refund).filter(
            Refund.order_id == order_id,
            Refund.status.in_(["pending", "completed"])
        ).first()

        if existing_refund:
            db.rollback()

            return {
                "success": False,
                "error": "DUPLICATE_REFUND",
                "existing_refund_id": existing_refund.refund_id
            }

        # 5. Prevent refund above original order amount.
        if amount_paise > order.total_amount_paise:
            db.rollback()

            return {
                "success": False,
                "error": "REFUND_EXCEEDS_ORDER_AMOUNT"
            }

        # 6. Create refund record.
        refund = Refund(
            refund_id=f"REF-{idempotency_key}",
            order_id=order_id,
            amount_paise=amount_paise,
            status="completed",
            idempotency_key=idempotency_key
        )

        db.add(refund)
        db.commit()
        db.refresh(refund)

        return {
            "success": True,
            "message": "Refund recorded successfully.",
            "refund_id": refund.refund_id,
            "amount_rupees": refund.amount_paise / 100,
            "status": refund.status,
            "duplicate_request": False
        }

    except IntegrityError:
        db.rollback()

        return {
            "success": False,
            "error": "DUPLICATE_OR_CONCURRENT_REQUEST",
            "message": "The request conflicted with an existing refund."
        }

    except Exception:
        db.rollback()
        raise
