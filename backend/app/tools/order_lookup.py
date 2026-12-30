
from sqlalchemy.orm import Session
from app.database.models import Order, Customer, Account, Shipment, Refund


def lookup_order(order_id: str, db: Session) -> dict:
    """
    Retrieve complete order information from the database.
    """

    order = db.query(Order).filter(
        Order.order_id == order_id
    ).first()

    if not order:
        return {
            "success": False,
            "error": "ORDER_NOT_FOUND",
            "message": f"Order {order_id} was not found."
        }

    customer = db.query(Customer).filter(
        Customer.customer_id == order.customer_id
    ).first()

    account = db.query(Account).filter(
        Account.customer_id == order.customer_id
    ).first()

    shipment = db.query(Shipment).filter(
        Shipment.order_id == order_id
    ).first()

    refunds = db.query(Refund).filter(
        Refund.order_id == order_id
    ).all()

    return {
        "success": True,
        "order": {
            "order_id": order.order_id,
            "customer_id": order.customer_id,
            "amount_paise": order.total_amount_paise,
            "amount_rupees": order.total_amount_paise / 100,
            "status": order.status
        },
        "customer": {
            "name": customer.name if customer else None,
            "email": customer.email if customer else None,
            "region": customer.region if customer else None,
            "tier": account.tier if account else None
        },
        "shipment": {
            "shipment_id": shipment.shipment_id,
            "tracking_number": shipment.tracking_number,
            "status": shipment.status
        } if shipment else None,
        "refunds": [
            {
                "refund_id": r.refund_id,
                "amount_paise": r.amount_paise,
                "status": r.status
            }
            for r in refunds
        ]
    }
