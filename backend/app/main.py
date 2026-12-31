from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.agent.orchestrator import handle_message
from app.api.agent import router as agent_router
from app.api.dashboard import router as dashboard_router
from app.api.knowledge import router as knowledge_router
from app.api.operations import router as operations_router
from app.config import APP_ENV, APP_NAME, APP_VERSION, CORS_ORIGINS
from app.database.db import Base, engine, get_db
from app.database.models import Order, Refund
from app.database.seed import seed_database
from app.rag.citations import detect_conflict, format_citations_list, resolve_conflict_note
from app.rag.retrieval import retriever
from app.schemas.api_schemas import ChatRequest, EligibilityRequest, RefundRequest
from app.tools.eligibility import check_refund_eligibility
from app.tools.order_lookup import lookup_order
from app.tools.refund_executor import execute_refund


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    seed_database()
    yield


app = FastAPI(
    title=APP_NAME,
    description=(
        "Enterprise AI-powered e-commerce support & refund operations platform "
        "featuring hybrid RAG, deterministic policy eligibility, human approval workflow, "
        "idempotent execution, Chaos Mode recovery, and prompt-injection defense."
    ),
    version=APP_VERSION,
    lifespan=lifespan,
)

allow_origins = CORS_ORIGINS if APP_ENV == "production" else ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=allow_origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount modular API routers
app.include_router(dashboard_router)
app.include_router(operations_router)
app.include_router(agent_router)
app.include_router(knowledge_router)


@app.get("/")
def root():
    return {
        "service": APP_NAME,
        "version": APP_VERSION,
        "status": "running",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "OpsLedger",
        "version": APP_VERSION,
        "database": "connected" if db_ok else "error",
    }


# ------------------------------------------------------------------
# Backwards-compatible root endpoints for existing scripts / tests
# ------------------------------------------------------------------
@app.get("/orders")
def get_orders_legacy(db: Session = Depends(get_db)):
    orders = db.query(Order).all()
    return [
        {
            "order_id": o.order_id,
            "customer_id": o.customer_id,
            "item_name": o.item_name,
            "item_category": o.item_category,
            "amount_rupees": round(o.total_amount_paise / 100, 2),
            "status": o.status,
        }
        for o in orders
    ]


@app.get("/orders/{order_id}")
def get_order_legacy(order_id: str, db: Session = Depends(get_db)):
    o = db.query(Order).filter(Order.order_id == order_id.upper()).first()
    if not o:
        raise HTTPException(status_code=404, detail="Order not found")
    return {
        "order_id": o.order_id,
        "customer_id": o.customer_id,
        "item_name": o.item_name,
        "item_category": o.item_category,
        "amount_rupees": round(o.total_amount_paise / 100, 2),
        "status": o.status,
    }


@app.get("/refunds")
def get_refunds_legacy(db: Session = Depends(get_db)):
    refunds = db.query(Refund).all()
    return [
        {
            "refund_id": r.refund_id,
            "order_id": r.order_id,
            "amount_rupees": round(r.amount_paise / 100, 2),
            "status": r.status,
            "transaction_ref": r.transaction_ref,
        }
        for r in refunds
    ]


@app.get("/tools/order-lookup/{order_id}")
def order_lookup_api(order_id: str, db: Session = Depends(get_db)):
    return lookup_order(order_id, db)


@app.post("/tools/eligibility")
def eligibility_api(request: EligibilityRequest, db: Session = Depends(get_db)):
    return check_refund_eligibility(request.order_id, db)


@app.post("/tools/refund-execute")
def refund_execute_api(request: RefundRequest, db: Session = Depends(get_db)):
    return execute_refund(
        order_id=request.order_id,
        amount_paise=request.amount_paise,
        approval_confirmed=request.approval_confirmed,
        idempotency_key=request.idempotency_key,
        db=db,
        approval_id=request.approval_id,
        reason=request.reason,
        enforce_eligibility=True,
    )


@app.post("/agent/chat")
def agent_chat_legacy(request: ChatRequest, db: Session = Depends(get_db)):
    return handle_message(
        session_id=request.session_id,
        message=request.message,
        db=db,
        chaos_mode=request.chaos_mode,
    )


@app.get("/rag/search")
def rag_search_legacy(q: str, top_k: int = 4):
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
        "conflict_note": resolve_conflict_note(results),
        "chunks": results,
    }
