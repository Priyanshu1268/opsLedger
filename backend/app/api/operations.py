from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.database.models import Account, Customer, Order, Refund, Shipment
from app.schemas.api_schemas import CustomerNoteUpdateRequest
from app.services.audit import log_audit_event
from app.tools.eligibility import check_refund_eligibility
from app.tools.order_lookup import lookup_order

router = APIRouter(prefix="/api", tags=["Orders, Customers, Shipments & Refunds"])


@router.get("/orders")
def list_orders(
    search: str = "",
    status: str = "",
    category: str = "",
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(Order)
    if status:
        q = q.filter(Order.status == status)
    if category:
        q = q.filter(Order.item_category == category)

    orders = q.all()
    cust_map = {c.customer_id: c for c in db.query(Customer).all()}
    acc_map = {a.customer_id: a for a in db.query(Account).all()}
    ship_map = {s.order_id: s for s in db.query(Shipment).all()}

    if search.strip():
        s = search.strip().lower()
        orders = [
            o for o in orders
            if s in o.order_id.lower()
            or s in o.item_name.lower()
            or s in o.customer_id.lower()
            or (o.customer_id in cust_map and s in cust_map[o.customer_id].name.lower())
        ]

    reverse = sort_dir.lower() == "desc"
    if sort_by == "amount":
        orders.sort(key=lambda o: o.total_amount_paise, reverse=reverse)
    elif sort_by == "order_id":
        orders.sort(key=lambda o: o.order_id, reverse=reverse)
    elif sort_by == "status":
        orders.sort(key=lambda o: o.status, reverse=reverse)
    else:
        orders.sort(key=lambda o: o.created_at or 0, reverse=reverse)

    total = len(orders)
    start = (page - 1) * page_size
    items = orders[start : start + page_size]

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "order_id": o.order_id,
                "customer_id": o.customer_id,
                "customer_name": cust_map[o.customer_id].name if o.customer_id in cust_map else o.customer_id,
                "customer_tier": acc_map[o.customer_id].tier if o.customer_id in acc_map else "Standard",
                "region": cust_map[o.customer_id].region if o.customer_id in cust_map else "",
                "fraud_flag": bool(cust_map[o.customer_id].fraud_flag) if o.customer_id in cust_map else False,
                "item_name": o.item_name,
                "item_category": o.item_category,
                "item_count": o.item_count,
                "amount_paise": o.total_amount_paise,
                "amount_rupees": round(o.total_amount_paise / 100, 2),
                "shipping_fee_rupees": round(o.shipping_fee_paise / 100, 2),
                "status": o.status,
                "shipment_status": ship_map[o.order_id].status if o.order_id in ship_map else None,
                "payment_method": o.payment_method,
                "payment_status": o.payment_status,
                "is_defective": o.is_defective,
                "is_opened": o.is_opened,
                "created_at": o.created_at.isoformat() if o.created_at else None,
                "delivered_at": o.delivered_at.isoformat() if o.delivered_at else None,
            }
            for o in items
        ],
    }


@router.get("/orders/{order_id}")
def get_order_detail(order_id: str, db: Session = Depends(get_db)):
    data = lookup_order(order_id, db)
    if not data.get("success"):
        raise HTTPException(status_code=404, detail=data.get("message", "Order not found"))
    data["eligibility"] = check_refund_eligibility(order_id, db)
    return data


@router.get("/customers")
def list_customers(
    search: str = "",
    tier: str = "",
    region: str = "",
    flagged_only: bool = False,
    db: Session = Depends(get_db),
):
    customers = db.query(Customer).order_by(Customer.customer_id.asc()).all()
    acc_map = {a.customer_id: a for a in db.query(Account).all()}
    orders_all = db.query(Order).all()
    refunds_all = db.query(Refund).all()

    order_counts: dict[str, int] = {}
    spend_map: dict[str, int] = {}
    order_to_cust: dict[str, str] = {}
    for o in orders_all:
        order_counts[o.customer_id] = order_counts.get(o.customer_id, 0) + 1
        spend_map[o.customer_id] = spend_map.get(o.customer_id, 0) + o.total_amount_paise
        order_to_cust[o.order_id] = o.customer_id

    refund_counts: dict[str, int] = {}
    for r in refunds_all:
        cid = order_to_cust.get(r.order_id)
        if cid:
            refund_counts[cid] = refund_counts.get(cid, 0) + 1

    out = []
    for c in customers:
        acc = acc_map.get(c.customer_id)
        c_tier = acc.tier if acc else "Standard"
        if tier and c_tier != tier:
            continue
        if region and c.region != region:
            continue
        if flagged_only and not c.fraud_flag:
            continue
        if search.strip():
            s = search.strip().lower()
            if s not in c.customer_id.lower() and s not in c.name.lower() and s not in c.email.lower():
                continue
        out.append({
            "customer_id": c.customer_id,
            "name": c.name,
            "email": c.email,
            "region": c.region,
            "phone_masked": c.phone_masked,
            "tier": c_tier,
            "account_status": acc.status if acc else "active",
            "fraud_flag": c.fraud_flag,
            "customer_notes": c.customer_notes,
            "order_count": order_counts.get(c.customer_id, 0),
            "refund_count": refund_counts.get(c.customer_id, 0),
            "total_spend_rupees": round(spend_map.get(c.customer_id, 0) / 100, 2),
            "created_at": c.created_at.isoformat() if c.created_at else None,
        })
    return {"total": len(out), "items": out}


@router.get("/customers/{customer_id}")
def get_customer_detail(customer_id: str, db: Session = Depends(get_db)):
    cid = customer_id.strip().upper()
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    account = db.query(Account).filter(Account.customer_id == cid).first()
    orders = db.query(Order).filter(Order.customer_id == cid).order_by(Order.created_at.desc()).all()
    order_ids = [o.order_id for o in orders]
    refunds = (
        db.query(Refund).filter(Refund.order_id.in_(order_ids)).order_by(Refund.created_at.desc()).all()
        if order_ids else []
    )
    return {
        "customer_id": customer.customer_id,
        "name": customer.name,
        "email": customer.email,
        "region": customer.region,
        "phone_masked": customer.phone_masked,
        "tier": account.tier if account else "Standard",
        "account_status": account.status if account else "active",
        "fraud_flag": customer.fraud_flag,
        "customer_notes": customer.customer_notes,
        "created_at": customer.created_at.isoformat() if customer.created_at else None,
        "orders": [
            {
                "order_id": o.order_id,
                "item_name": o.item_name,
                "item_category": o.item_category,
                "amount_rupees": round(o.total_amount_paise / 100, 2),
                "status": o.status,
                "created_at": o.created_at.isoformat() if o.created_at else None,
            }
            for o in orders
        ],
        "refunds": [
            {
                "refund_id": r.refund_id,
                "order_id": r.order_id,
                "amount_rupees": round(r.amount_paise / 100, 2),
                "status": r.status,
                "reason": r.reason,
                "transaction_ref": r.transaction_ref,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in refunds
        ],
    }


@router.patch("/customers/{customer_id}/notes")
def update_customer_notes(
    customer_id: str,
    body: CustomerNoteUpdateRequest,
    db: Session = Depends(get_db),
):
    cid = customer_id.strip().upper()
    customer = db.query(Customer).filter(Customer.customer_id == cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    customer.customer_notes = body.customer_notes
    log_audit_event(
        db,
        event_type="CUSTOMER_NOTES_UPDATED",
        entity_type="customer",
        entity_id=cid,
        actor="ops-user",
        details={"length": len(body.customer_notes)},
    )
    db.commit()
    return {"success": True, "customer_id": cid, "customer_notes": customer.customer_notes}


@router.get("/shipments")
def list_shipments(
    search: str = "",
    status: str = "",
    carrier: str = "",
    db: Session = Depends(get_db),
):
    q = db.query(Shipment)
    if status:
        q = q.filter(Shipment.status == status)
    if carrier:
        q = q.filter(Shipment.carrier == carrier)
    shipments = q.order_by(Shipment.updated_at.desc()).all()
    order_map = {o.order_id: o for o in db.query(Order).all()}
    cust_map = {c.customer_id: c.name for c in db.query(Customer).all()}

    out = []
    for s in shipments:
        order = order_map.get(s.order_id)
        cname = cust_map.get(order.customer_id, "") if order else ""
        if search.strip():
            term = search.strip().lower()
            if (
                term not in s.shipment_id.lower()
                and term not in s.order_id.lower()
                and term not in s.tracking_number.lower()
                and term not in s.carrier.lower()
                and term not in cname.lower()
            ):
                continue
        out.append({
            "shipment_id": s.shipment_id,
            "order_id": s.order_id,
            "customer_name": cname,
            "item_name": order.item_name if order else "",
            "tracking_number": s.tracking_number,
            "carrier": s.carrier,
            "status": s.status,
            "expected_delivery": s.expected_delivery.isoformat() if s.expected_delivery else None,
            "actual_delivery": s.actual_delivery.isoformat() if s.actual_delivery else None,
            "updated_at": s.updated_at.isoformat() if s.updated_at else None,
        })
    carriers = sorted({s.carrier for s in db.query(Shipment).all()})
    return {"total": len(out), "carriers": carriers, "items": out}


@router.get("/refunds")
def list_refunds(
    search: str = "",
    status: str = "",
    db: Session = Depends(get_db),
):
    q = db.query(Refund)
    if status:
        q = q.filter(Refund.status == status)
    refunds = q.order_by(Refund.created_at.desc()).all()
    order_map = {o.order_id: o for o in db.query(Order).all()}
    cust_map = {c.customer_id: c.name for c in db.query(Customer).all()}

    out = []
    for r in refunds:
        order = order_map.get(r.order_id)
        cname = cust_map.get(order.customer_id, "") if order else ""
        if search.strip():
            term = search.strip().lower()
            if (
                term not in r.refund_id.lower()
                and term not in r.order_id.lower()
                and term not in (r.transaction_ref or "").lower()
                and term not in cname.lower()
                and term not in r.reason.lower()
            ):
                continue
        out.append({
            "refund_id": r.refund_id,
            "order_id": r.order_id,
            "customer_name": cname,
            "item_name": order.item_name if order else "",
            "amount_paise": r.amount_paise,
            "amount_rupees": round(r.amount_paise / 100, 2),
            "restocking_fee_rupees": round(r.restocking_fee_paise / 100, 2),
            "shipping_refund_rupees": round(r.shipping_refund_paise / 100, 2),
            "reason": r.reason,
            "status": r.status,
            "transaction_ref": r.transaction_ref,
            "idempotency_key": r.idempotency_key,
            "approval_id": r.approval_id,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        })
    return {"total": len(out), "items": out}
