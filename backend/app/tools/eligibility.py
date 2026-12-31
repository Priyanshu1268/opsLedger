from datetime import date, datetime
from sqlalchemy.orm import Session

from app.config import POLICY_REFERENCE_DATE
from app.database.models import Account, Customer, Order, Refund, Shipment

ADDENDUM_EFFECTIVE_DATE = date(2026, 12, 15)


def _reference_date() -> date:
    try:
        return datetime.strptime(POLICY_REFERENCE_DATE, "%Y-%m-%d").date()
    except ValueError:
        return date(2026, 12, 31)


def _approval_level(refund_amount_paise: int, fraud_flag: bool = False) -> str:
    if fraud_flag:
        return "trust_and_safety"
    if refund_amount_paise >= 2500000:  # >= ₹25,000
        return "manager"
    if refund_amount_paise >= 500000:  # >= ₹5,000
        return "operations_lead"
    return "support_agent"


def _payment_note(region: str, payment_method: str) -> str:
    if region == "IN" and payment_method == "cod":
        return "Per [regional_exceptions.md — RE-01: Regional handling], COD refunds in India are disbursed via UPI or bank transfer within 7 business days."
    return "Per [payment_policy.md — PM-01: Refund Disbursement & Duplicate Prevention], approved refunds return to the original payment method within 5 to 7 business days."


def check_refund_eligibility(
    order_id: str,
    db: Session,
    policy_rules: dict | None = None,
    reference_date: date | None = None,
) -> dict:
    """
    Deterministic Python Refund Eligibility Engine implementing ALL 10 operational policies.
    The LLM NEVER calculates refund eligibility or monetary values.
    All monetary calculations use integer paise arithmetic.
    """
    cleaned = (order_id or "").strip().upper()
    order = db.query(Order).filter(Order.order_id == cleaned).first()
    if not order:
        return {
            "eligible": False,
            "order_id": cleaned,
            "reason": f"Order {cleaned} was not found.",
            "applied_policies": [],
            "conflicts_resolved": [],
            "refund_amount_paise": 0,
            "refund_amount_rupees": 0.0,
            "restocking_fee_bps": 0,
            "restocking_fee_paise": 0,
            "shipping_refund_paise": 0,
            "required_approval_level": "support_agent",
            "escalation_reason": "ORDER_NOT_FOUND",
            "action_type": "none",
        }

    customer = db.query(Customer).filter(Customer.customer_id == order.customer_id).first()
    account = db.query(Account).filter(Account.customer_id == order.customer_id).first()
    shipment = db.query(Shipment).filter(Shipment.order_id == cleaned).first()

    tier = account.tier if account else "Standard"
    region = customer.region if customer else "US"
    fraud_flag = bool(customer.fraud_flag) if customer else False
    ref_day = reference_date or _reference_date()
    policies: list[str] = []
    conflicts: list[str] = []

    base_result = {
        "order_id": order.order_id,
        "customer_tier": tier,
        "region": region,
        "item_category": order.item_category,
        "order_status": order.status,
        "is_defective": bool(order.is_defective),
        "is_opened": bool(order.is_opened),
        "original_amount_paise": order.total_amount_paise,
        "shipping_fee_paise": order.shipping_fee_paise,
        "payment_note": _payment_note(region, order.payment_method),
        "days_since_delivery": None,
        "return_window_days": None,
        "restocking_fee_bps": 0,
        "restocking_fee_paise": 0,
        "shipping_refund_paise": 0,
        "refund_amount_paise": 0,
        "refund_amount_rupees": 0.0,
        "applied_policies": policies,
        "conflicts_resolved": conflicts,
        "required_approval_level": "support_agent",
        "escalation_reason": None,
        "action_type": "refund",
    }

    # Rule 1: Fraud escalation gate (FR-01) — highest precedence!
    if fraud_flag:
        policies.append("[fraud_escalation.md — FR-01: Escalation triggers]")
        return {
            **base_result,
            "eligible": False,
            "reason": "Order is blocked from automated refunds because the customer account has fraud_flag=true. Escalated to Trust & Safety.",
            "required_approval_level": "trust_and_safety",
            "escalation_reason": "FRAUD_FLAG_ESCALATION",
            "action_type": "escalate",
        }

    # Rule 2: Duplicate / existing refund prevention (PM-01)
    existing_refund = (
        db.query(Refund)
        .filter(
            Refund.order_id == cleaned,
            Refund.status.in_(["pending", "approved", "processing", "completed"]),
        )
        .first()
    )
    if existing_refund:
        policies.append("[payment_policy.md — PM-01: Refund Disbursement & Duplicate Prevention]")
        return {
            **base_result,
            "eligible": False,
            "reason": f"A {existing_refund.status} refund ({existing_refund.refund_id}) already exists for this order. An order may never be refunded twice.",
            "existing_refund_id": existing_refund.refund_id,
            "existing_refund_status": existing_refund.status,
            "escalation_reason": "DUPLICATE_REFUND",
            "action_type": "none",
        }

    # Rule 3: Pre-dispatch cancellation (SH-02)
    if order.status in ("pending", "processing"):
        refund_paise = order.total_amount_paise + order.shipping_fee_paise
        policies.append("[shipping_policy.md — SH-02: Cancellation]")
        policies.append("[payment_policy.md — PM-01: Refund Disbursement & Duplicate Prevention]")
        return {
            **base_result,
            "eligible": True,
            "action_type": "cancel_and_refund",
            "shipping_refund_paise": order.shipping_fee_paise,
            "refund_amount_paise": refund_paise,
            "refund_amount_rupees": round(refund_paise / 100, 2),
            "required_approval_level": _approval_level(refund_paise),
            "reason": (
                f"Order is in '{order.status}' status prior to shipment dispatch. "
                f"Eligible for cancellation and full refund of ₹{refund_paise / 100:,.2f} (including ₹{order.shipping_fee_paise / 100:,.2f} shipping)."
            ),
        }

    # Rule 4: Already cancelled, unrefunded order (SH-02)
    if order.status == "cancelled":
        refund_paise = order.total_amount_paise + order.shipping_fee_paise
        policies.append("[shipping_policy.md — SH-02: Cancellation]")
        policies.append("[payment_policy.md — PM-01: Refund Disbursement & Duplicate Prevention]")
        return {
            **base_result,
            "eligible": True,
            "action_type": "refund",
            "shipping_refund_paise": order.shipping_fee_paise,
            "refund_amount_paise": refund_paise,
            "refund_amount_rupees": round(refund_paise / 100, 2),
            "required_approval_level": _approval_level(refund_paise),
            "reason": (
                f"Order is cancelled and has no prior refund. "
                f"Eligible for full refund of ₹{refund_paise / 100:,.2f} (including shipping)."
            ),
        }

    # Rule 5: Shipped / in-transit / delayed (SH-02)
    if order.status != "delivered":
        policies.append("[shipping_policy.md — SH-02: Cancellation]")
        ship_status = shipment.status if shipment else order.status
        return {
            **base_result,
            "eligible": False,
            "escalation_reason": "ORDER_IN_TRANSIT",
            "action_type": "escalate",
            "reason": (
                f"Order status is '{order.status}' (shipment: '{ship_status}'). "
                "Once shipped, cancellation and immediate refund are not guaranteed. Escalate to operations or wait for delivery."
            ),
        }

    # Delivered order checks
    delivered_date = order.delivered_at.date() if order.delivered_at else ref_day
    days_since = max(0, (ref_day - delivered_date).days)
    base_result["days_since_delivery"] = days_since

    # Rule 6: Damaged / Defective item override (DI-01 & RP-02 override RP-01!)
    if order.is_defective:
        if days_since <= 7:
            refund_paise = order.total_amount_paise + order.shipping_fee_paise
            policies.append("[damaged_item_policy.md — DI-01: Damaged or Defective Claims]")
            policies.append("[refund_policy.md — RP-02: Exceptions]")
            conflicts.append("DI-01 / RP-02 override the standard RP-01 15% restocking fee for defective/damaged items.")
            return {
                **base_result,
                "eligible": True,
                "return_window_days": 7,
                "restocking_fee_bps": 0,
                "restocking_fee_paise": 0,
                "shipping_refund_paise": order.shipping_fee_paise,
                "refund_amount_paise": refund_paise,
                "refund_amount_rupees": round(refund_paise / 100, 2),
                "required_approval_level": _approval_level(refund_paise),
                "reason": (
                    f"Defective/damaged item reported {days_since} days after delivery (within 7-day DI-01 window). "
                    f"Eligible for 100% refund + shipping (₹{refund_paise / 100:,.2f}) with 0% restocking fee."
                ),
            }
        # Outside 7-day damaged claim window -> Electronics 1-year warranty replacement (WA-01)
        if order.item_category == "Electronics" and days_since <= 365:
            policies.append("[damaged_item_policy.md — DI-01: Damaged or Defective Claims]")
            policies.append("[warranty_policy.md — WA-01: Coverage]")
            return {
                **base_result,
                "eligible": False,
                "return_window_days": 7,
                "escalation_reason": "WARRANTY_REPLACEMENT_ONLY",
                "action_type": "warranty_claim",
                "reason": (
                    f"Defective Electronics reported {days_since} days after delivery — past the 7-day cash refund window (DI-01), "
                    "but covered under the 1-year limited manufacturer warranty (WA-01) for replacement rather than cash refund."
                ),
            }
        policies.append("[damaged_item_policy.md — DI-01: Damaged or Defective Claims]")
        return {
            **base_result,
            "eligible": False,
            "return_window_days": 7,
            "escalation_reason": "DAMAGE_WINDOW_EXPIRED",
            "action_type": "escalate",
            "reason": f"Defective/damaged item reported {days_since} days after delivery, outside the 7-day reporting window.",
        }

    # Rule 7: Non-returnable final sale items (RT-01)
    if order.item_category in ("Digital", "Perishable"):
        policies.append("[returns_policy.md — RT-01: Return Eligibility]")
        return {
            **base_result,
            "eligible": False,
            "escalation_reason": "FINAL_SALE_CATEGORY",
            "action_type": "none",
            "reason": f"{order.item_category} goods are final sale and non-returnable unless defective or undelivered (RT-01).",
        }

    # Rule 8: Return window & restocking fee precedence (ADD-01, AT-01, RP-01, RP-02, RE-01)
    is_electronics_addendum = (
        order.item_category == "Electronics" and delivered_date >= ADDENDUM_EFFECTIVE_DATE
    )

    if tier == "Enterprise":
        window_days = 45
        fee_bps = 0
        policies.append("[account_tier_rules.md — AT-01: Customer tiers]")
        policies.append("[refund_policy.md — RP-02: Exceptions]")
        if is_electronics_addendum:
            policies.append("[policy_addendum_2026-12-15.md — ADD-01: Electronics Return Window Update (Effective 2026-12-15)]")
            conflicts.append("Enterprise tier remains exempt from ADD-01 shortened window and RP-01 restocking fee under RP-02/AT-01.")
        else:
            conflicts.append("AT-01 / RP-02 override RP-01: Enterprise accounts receive a 45-day window and 0% restocking fee.")
    elif is_electronics_addendum:
        window_days = 14
        fee_bps = 1500 if (order.is_opened and days_since > 7) else 0
        policies.append("[policy_addendum_2026-12-15.md — ADD-01: Electronics Return Window Update (Effective 2026-12-15)]")
        policies.append("[refund_policy.md — RP-01: Standard refund window]")
        conflicts.append(
            "ADD-01 (effective 2026-12-15) supersedes RP-01/RT-01 for Electronics delivered on or after 2026-12-15: "
            "window shortened from 30 days to 14 days; 15% restocking fee applies after day 7 for opened, non-defective items."
        )
    elif tier == "Plus":
        window_days = 30
        fee_bps = 1000 if days_since > 14 else 0
        policies.append("[account_tier_rules.md — AT-01: Customer tiers]")
        policies.append("[refund_policy.md — RP-01: Standard refund window]")
        if fee_bps > 0:
            conflicts.append("AT-01 Plus tier rule overrides RP-01 standard 15% fee with a reduced 10% (1,000 bps) restocking fee after day 14.")
    else:
        window_days = 30
        fee_bps = 1500 if days_since > 14 else 0
        policies.append("[refund_policy.md — RP-01: Standard refund window]")

    if region == "EU":
        policies.append("[regional_exceptions.md — RE-01: Regional handling]")
    elif region == "IN" and order.payment_method == "cod":
        policies.append("[regional_exceptions.md — RE-01: Regional handling]")

    base_result["return_window_days"] = window_days

    if days_since > window_days:
        return {
            **base_result,
            "eligible": False,
            "escalation_reason": "RETURN_WINDOW_EXPIRED",
            "action_type": "none",
            "reason": (
                f"Order delivered {days_since} days ago ({delivered_date.isoformat()}), which exceeds the applicable "
                f"{window_days}-day return window for {tier} tier / {order.item_category}."
            ),
        }

    # Optional explicit cap from caller rules while never letting caller waive mandatory fees
    max_refund = (policy_rules or {}).get("max_refund_paise", 100000000)

    # Exact integer arithmetic in paise (no floating-point rounding drift!)
    restocking_fee_paise = (order.total_amount_paise * fee_bps) // 10000
    shipping_refund_paise = 0  # Non-defective shipping is non-refundable per RP-01
    refund_amount_paise = min(order.total_amount_paise - restocking_fee_paise, max_refund)

    if refund_amount_paise <= 0:
        return {
            **base_result,
            "eligible": False,
            "escalation_reason": "INVALID_REFUND_AMOUNT",
            "action_type": "none",
            "reason": "Calculated refund amount is zero or invalid.",
        }

    fee_desc = (
        f"0% restocking fee"
        if fee_bps == 0
        else f"{fee_bps / 100:.0f}% restocking fee (₹{restocking_fee_paise / 100:,.2f})"
    )
    return {
        **base_result,
        "eligible": True,
        "restocking_fee_bps": fee_bps,
        "restocking_fee_paise": restocking_fee_paise,
        "shipping_refund_paise": shipping_refund_paise,
        "refund_amount_paise": refund_amount_paise,
        "refund_amount_rupees": round(refund_amount_paise / 100, 2),
        "required_approval_level": _approval_level(refund_amount_paise),
        "reason": (
            f"Eligible for refund (delivered {days_since} days ago; {window_days}-day window). "
            f"Order subtotal: ₹{order.total_amount_paise / 100:,.2f}, {fee_desc}, "
            f"non-refundable shipping: ₹{order.shipping_fee_paise / 100:,.2f} → "
            f"Net refund: ₹{refund_amount_paise / 100:,.2f}."
        ),
    }
