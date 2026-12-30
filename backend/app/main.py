from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.agent.orchestrator import handle_message

from app.database.db import Base, engine, get_db
from app.database.models import Customer, Account, Order, Shipment, Refund
from app.tools.order_lookup import lookup_order
from app.tools.eligibility import check_refund_eligibility
from app.tools.refund_executor import execute_refund
from app.rag.retrieval import retriever
from app.rag.citations import format_citations_list, detect_conflict

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="OpsLedger API",
    description="Agentic AI Customer Support and Refund System",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    session_id: str = "default"
    message: str
    chaos_mode: bool = False

class EligibilityRequest(BaseModel):
    order_id: str


class RefundRequest(BaseModel):
    order_id: str
    amount_paise: int = Field(gt=0)
    approval_confirmed: bool
    idempotency_key: str = Field(min_length=1, max_length=100)


DEMO_POLICY_RULES = {
    "refundable_statuses": ["delivered", "cancelled"],
    "restocking_fee_bps": 0,
    "max_refund_paise": 100000000
}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "OpsLedger"
    }


@app.get("/orders")
def get_orders(db: Session = Depends(get_db)):
    orders = db.query(Order).all()

    return [
        {
            "order_id": order.order_id,
            "customer_id": order.customer_id,
            "amount_rupees": order.total_amount_paise / 100,
            "status": order.status
        }
        for order in orders
    ]


@app.get("/orders/{order_id}")
def get_order(order_id: str, db: Session = Depends(get_db)):
    order = db.query(Order).filter(
        Order.order_id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    return {
        "order_id": order.order_id,
        "customer_id": order.customer_id,
        "amount_rupees": order.total_amount_paise / 100,
        "status": order.status
    }


@app.get("/refunds")
def get_refunds(db: Session = Depends(get_db)):
    refunds = db.query(Refund).all()

    return [
        {
            "refund_id": r.refund_id,
            "order_id": r.order_id,
            "amount_rupees": r.amount_paise / 100,
            "status": r.status
        }
        for r in refunds
    ]


@app.get("/tools/order-lookup/{order_id}")
def order_lookup_api(
    order_id: str,
    db: Session = Depends(get_db)
):
    return lookup_order(order_id, db)


@app.post("/tools/eligibility")
def eligibility_api(
    request: EligibilityRequest,
    db: Session = Depends(get_db)
):
    return check_refund_eligibility(
        request.order_id,
        db,
        DEMO_POLICY_RULES
    )


@app.post("/tools/refund-execute")
def refund_execute_api(
    request: RefundRequest,
    db: Session = Depends(get_db)
):
    return execute_refund(
        request.order_id,
        request.amount_paise,
        request.approval_confirmed,
        request.idempotency_key,
        db
    )


@app.get("/")
def root():
    return {
        "service": "OpsLedger API",
        "status": "running",
        "docs": "/docs",
        "health": "/health",
    }


@app.post("/agent/chat")
def agent_chat_api(request: ChatRequest, db: Session = Depends(get_db)):
    return handle_message(
        session_id=request.session_id,
        message=request.message,
        db=db,
        chaos_mode=request.chaos_mode,
    )

@app.get("/rag/search")
def rag_search_api(q: str, top_k: int = 4):
    results = retriever.search(q, top_k=top_k)
    if not results:
        return {
            "query": q,
            "answered": False,
            "message": "I don't know — this is not covered in the policy documents. Escalating to a human agent.",
            "citations": [],
            "conflict_detected": False,
            "chunks": [],
        }

    return {
        "query": q,
        "answered": True,
        "citations": format_citations_list(results),
        "conflict_detected": detect_conflict(results),
        "chunks": results,
    }