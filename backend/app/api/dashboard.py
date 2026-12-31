import json
from collections import Counter, defaultdict
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agent.llm import llm_status
from app.database.db import get_db
from app.database.models import (
    AgentExecutionTrace,
    ApprovalRequest,
    AuditLog,
    Customer,
    EvaluationRun,
    Order,
    PolicyDocument,
    Refund,
    Shipment,
)

router = APIRouter(prefix="/api", tags=["Dashboard & Search"])


@router.get("/dashboard/stats")
def get_dashboard_stats(db: Session = Depends(get_db)):
    orders = db.query(Order).all()
    customers = db.query(Customer).all()
    refunds = db.query(Refund).all()
    shipments = db.query(Shipment).all()
    approvals = db.query(ApprovalRequest).all()
    traces = db.query(AgentExecutionTrace).all()
    latest_eval = db.query(EvaluationRun).order_by(EvaluationRun.id.desc()).first()

    completed_refunds = [r for r in refunds if r.status == "completed"]
    failed_refunds = [r for r in refunds if r.status in ("failed", "escalated")]
    pending_approvals = [a for a in approvals if a.status == "PENDING"]
    total_refund_paise = sum(r.amount_paise for r in completed_refunds)

    # Order & refund status distributions
    order_status_counts = Counter(o.status for o in orders)
    refund_status_counts = Counter(r.status for r in refunds)
    shipment_status_counts = Counter(s.status for s in shipments)

    # Orders & revenue over time (grouped by YYYY-MM-DD)
    orders_by_day: dict[str, dict] = defaultdict(lambda: {"date": "", "orders": 0, "revenue_rupees": 0.0})
    for o in sorted(orders, key=lambda x: x.created_at):
        day = o.created_at.strftime("%b %d") if o.created_at else "Unknown"
        orders_by_day[day]["date"] = day
        orders_by_day[day]["orders"] += 1
        orders_by_day[day]["revenue_rupees"] = round(orders_by_day[day]["revenue_rupees"] + (o.total_amount_paise / 100), 2)

    refunds_by_day: dict[str, dict] = defaultdict(lambda: {"date": "", "count": 0, "amount_rupees": 0.0})
    for r in sorted(refunds, key=lambda x: x.created_at):
        day = r.created_at.strftime("%b %d") if r.created_at else "Unknown"
        refunds_by_day[day]["date"] = day
        refunds_by_day[day]["count"] += 1
        refunds_by_day[day]["amount_rupees"] = round(refunds_by_day[day]["amount_rupees"] + (r.amount_paise / 100), 2)

    # Agent activity stats
    trace_status_counts = Counter(t.status for t in traces)
    resolved_traces = trace_status_counts.get("success", 0)
    failed_traces = trace_status_counts.get("failed", 0) + trace_status_counts.get("blocked", 0)
    total_traces = len(traces)
    resolution_rate = round((resolved_traces / total_traces) * 100, 1) if total_traces else 100.0

    # Agent activity series (by trace status)
    agent_activity = [
        {"name": "Success", "value": trace_status_counts.get("success", 0)},
        {"name": "Escalated", "value": trace_status_counts.get("escalated", 0)},
        {"name": "Blocked", "value": trace_status_counts.get("blocked", 0)},
        {"name": "Failed", "value": trace_status_counts.get("failed", 0)},
    ]

    ops_outcome = [
        {"name": "Succeeded", "value": len(completed_refunds) + resolved_traces},
        {"name": "Failed / Blocked", "value": len(failed_refunds) + failed_traces},
        {"name": "Pending", "value": len(pending_approvals)},
    ]

    recent_orders = (
        db.query(Order).order_by(Order.created_at.desc()).limit(6).all()
    )
    cust_map = {c.customer_id: c.name for c in customers}

    recent_refunds = (
        db.query(Refund).order_by(Refund.created_at.desc()).limit(6).all()
    )
    recent_approvals = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.status == "PENDING")
        .order_by(ApprovalRequest.created_at.desc())
        .limit(5)
        .all()
    )
    recent_audits = (
        db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(8).all()
    )

    return {
        "kpis": {
            "total_orders": len(orders),
            "total_customers": len(customers),
            "total_refunds": len(refunds),
            "total_refund_amount_rupees": round(total_refund_paise / 100, 2),
            "pending_approvals": len(pending_approvals),
            "failed_operations": len(failed_refunds) + failed_traces,
            "agent_resolution_rate": resolution_rate,
            "eval_pass_rate": latest_eval.pass_rate if latest_eval else 0.0,
            "fraud_flagged_customers": sum(1 for c in customers if c.fraud_flag),
            "delayed_shipments": shipment_status_counts.get("delayed", 0),
        },
        "charts": {
            "orders_over_time": list(orders_by_day.values())[-12:],
            "refund_trends": list(refunds_by_day.values())[-10:],
            "order_status_distribution": [
                {"name": k, "value": v} for k, v in order_status_counts.items()
            ],
            "refund_status_distribution": [
                {"name": k, "value": v} for k, v in refund_status_counts.items()
            ],
            "agent_activity": agent_activity,
            "operations_outcome": ops_outcome,
        },
        "recent_orders": [
            {
                "order_id": o.order_id,
                "customer_name": cust_map.get(o.customer_id, o.customer_id),
                "item_name": o.item_name,
                "amount_rupees": round(o.total_amount_paise / 100, 2),
                "status": o.status,
                "created_at": o.created_at.isoformat() if o.created_at else None,
            }
            for o in recent_orders
        ],
        "recent_refunds": [
            {
                "refund_id": r.refund_id,
                "order_id": r.order_id,
                "amount_rupees": round(r.amount_paise / 100, 2),
                "status": r.status,
                "transaction_ref": r.transaction_ref,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in recent_refunds
        ],
        "pending_approvals": [
            {
                "approval_id": a.approval_id,
                "order_id": a.order_id,
                "amount_rupees": round(a.amount_paise / 100, 2),
                "required_approval_level": a.required_approval_level,
                "action_type": a.action_type,
                "reason": a.reason,
                "idempotency_key": a.idempotency_key,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in recent_approvals
        ],
        "recent_activities": [
            {
                "event_id": a.event_id,
                "event_type": a.event_type,
                "severity": a.severity,
                "actor": a.actor,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "details": json.loads(a.details_json or "{}"),
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in recent_audits
        ],
        "system_health": {
            "api": "healthy",
            "database": "connected",
            "policies_indexed": db.query(PolicyDocument).count(),
            "llm": llm_status(),
            "latest_eval_suite": latest_eval.suite if latest_eval else None,
            "latest_eval_p95_ms": latest_eval.p95_ms if latest_eval else 0.0,
        },
    }


@router.get("/search")
def global_search(q: str = Query(default="", min_length=0), db: Session = Depends(get_db)):
    term = q.strip().lower()
    if not term:
        return {"orders": [], "customers": [], "refunds": [], "policies": []}

    orders = [
        {
            "order_id": o.order_id,
            "item_name": o.item_name,
            "status": o.status,
            "amount_rupees": round(o.total_amount_paise / 100, 2),
        }
        for o in db.query(Order).all()
        if term in o.order_id.lower() or term in o.item_name.lower() or term in o.customer_id.lower()
    ][:6]

    customers = [
        {
            "customer_id": c.customer_id,
            "name": c.name,
            "email": c.email,
            "region": c.region,
        }
        for c in db.query(Customer).all()
        if term in c.customer_id.lower() or term in c.name.lower() or term in c.email.lower()
    ][:6]

    refunds = [
        {
            "refund_id": r.refund_id,
            "order_id": r.order_id,
            "status": r.status,
            "amount_rupees": round(r.amount_paise / 100, 2),
        }
        for r in db.query(Refund).all()
        if term in r.refund_id.lower() or term in r.order_id.lower()
    ][:6]

    policies = [
        {
            "doc_id": p.doc_id,
            "filename": p.filename,
            "title": p.title,
            "category": p.category,
        }
        for p in db.query(PolicyDocument).all()
        if term in p.filename.lower() or term in p.title.lower() or term in p.content.lower()
    ][:6]

    return {
        "orders": orders,
        "customers": customers,
        "refunds": refunds,
        "policies": policies,
    }
