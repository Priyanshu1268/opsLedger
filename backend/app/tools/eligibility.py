
from sqlalchemy.orm import Session
from app.database.models import Order, Refund


def check_refund_eligibility(
    order_id: str,
    db: Session,
    policy_rules: dict
) -> dict:
    """
    Check refund eligibility using backend rules.
    The policy configuration must come from approved policy data.
    """

    order = db.query(Order).filter(
        Order.order_id == order_id
    ).first()

    if not order:
        return {
            "eligible": False,
            "reason": "Order not found."
        }

    existing_refund = db.query(Refund).filter(
        Refund.order_id == order_id,
        Refund.status.in_(["pending", "completed"])
    ).first()

    if existing_refund:
        return {
            "eligible": False,
            "reason": "A refund already exists for this order.",
            "existing_refund_id": existing_refund.refund_id,
            "existing_refund_status": existing_refund.status
        }

    refundable_statuses = policy_rules["refundable_statuses"]

    if order.status not in refundable_statuses:
        return {
            "eligible": False,
            "reason": f"Order status '{order.status}' is not refundable."
        }

    # Refund calculation is integer-based.
    restocking_fee_bps = policy_rules["restocking_fee_bps"]

    fee = (
        order.total_amount_paise * restocking_fee_bps
    ) // 10000

    refund_amount = order.total_amount_paise - fee

    max_refund = policy_rules["max_refund_paise"]

    refund_amount = min(refund_amount, max_refund)

    if refund_amount <= 0:
        return {
            "eligible": False,
            "reason": "Calculated refund amount is invalid."
        }

    return {
        "eligible": True,
        "order_id": order_id,
        "original_amount_paise": order.total_amount_paise,
        "restocking_fee_paise": fee,
        "refund_amount_paise": refund_amount,
        "refund_amount_rupees": refund_amount / 100,
        "reason": "Order passed the configured eligibility checks."
    }
