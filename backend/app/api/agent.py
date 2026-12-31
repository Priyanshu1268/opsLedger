import json
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.agent.memory import (
    clear_conversation,
    get_conversation_history,
    get_or_create_conversation,
)
from app.agent.orchestrator import handle_message
from app.database.db import get_db
from app.database.models import (
    AgentExecutionTrace,
    ApprovalRequest,
    AppSetting,
    Conversation,
    Message,
)
from app.safety.recovery import (
    execute_chaos_503_scenario,
    execute_chaos_partial_failure_scenario,
)
from app.schemas.api_schemas import (
    ApprovalDecisionRequest,
    ChaosRunRequest,
    ChatRequest,
    ConversationCreateRequest,
    ConversationUpdateRequest,
)
from app.services.audit import log_audit_event
from app.tools.order_lookup import lookup_order
from app.tools.refund_executor import execute_refund

router = APIRouter(prefix="/api", tags=["Agent, Conversations, Approvals & Traces"])


def _utcnow():
    return datetime.now(timezone.utc)


@router.get("/conversations")
def list_conversations(
    search: str = "",
    saved_only: bool = False,
    db: Session = Depends(get_db),
):
    q = db.query(Conversation)
    if saved_only:
        q = q.filter(Conversation.is_saved.is_(True))
    convs = q.order_by(Conversation.updated_at.desc()).all()
    out = []
    for c in convs:
        if search.strip():
            s = search.strip().lower()
            if s not in c.title.lower() and s not in (c.active_order_id or "").lower() and s not in c.session_id.lower():
                continue
        msg_count = db.query(Message).filter(Message.conversation_id == c.id).count()
        out.append({
            "session_id": c.session_id,
            "title": c.title,
            "active_order_id": c.active_order_id,
            "is_saved": c.is_saved,
            "message_count": msg_count,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "updated_at": c.updated_at.isoformat() if c.updated_at else None,
        })
    return {"items": out}


@router.post("/conversations")
def create_conversation(body: ConversationCreateRequest, db: Session = Depends(get_db)):
    session_id = f"conv-{uuid.uuid4().hex[:8]}"
    conv = get_or_create_conversation(db, session_id, title=body.title)
    return {
        "session_id": conv.session_id,
        "title": conv.title,
        "active_order_id": conv.active_order_id,
        "is_saved": conv.is_saved,
        "messages": [],
    }


@router.get("/conversations/{session_id}")
def get_conversation(session_id: str, db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.session_id == session_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {
        "session_id": conv.session_id,
        "title": conv.title,
        "active_order_id": conv.active_order_id,
        "is_saved": conv.is_saved,
        "messages": get_conversation_history(db, session_id, limit=100),
        "order_context": lookup_order(conv.active_order_id, db) if conv.active_order_id else None,
    }


@router.patch("/conversations/{session_id}")
def update_conversation(
    session_id: str,
    body: ConversationUpdateRequest,
    db: Session = Depends(get_db),
):
    conv = db.query(Conversation).filter(Conversation.session_id == session_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if body.title is not None:
        conv.title = body.title
    if body.is_saved is not None:
        conv.is_saved = body.is_saved
    conv.updated_at = _utcnow()
    db.commit()
    return {
        "session_id": conv.session_id,
        "title": conv.title,
        "is_saved": conv.is_saved,
    }


@router.delete("/conversations/{session_id}/messages")
def clear_conversation_messages(session_id: str, db: Session = Depends(get_db)):
    clear_conversation(db, session_id)
    return {"success": True, "session_id": session_id}


@router.post("/agent/chat")
def agent_chat(body: ChatRequest, db: Session = Depends(get_db)):
    return handle_message(
        session_id=body.session_id,
        message=body.message,
        db=db,
        chaos_mode=body.chaos_mode,
    )


@router.get("/approvals")
def list_approvals(status: str = "", db: Session = Depends(get_db)):
    q = db.query(ApprovalRequest)
    if status:
        q = q.filter(ApprovalRequest.status == status.upper())
    items = q.order_by(ApprovalRequest.created_at.desc()).all()
    return {
        "total": len(items),
        "items": [
            {
                "approval_id": a.approval_id,
                "session_id": a.session_id,
                "order_id": a.order_id,
                "action_type": a.action_type,
                "amount_paise": a.amount_paise,
                "amount_rupees": round(a.amount_paise / 100, 2),
                "restocking_fee_paise": a.restocking_fee_paise,
                "shipping_refund_paise": a.shipping_refund_paise,
                "reason": a.reason,
                "applicable_policy": a.applicable_policy,
                "required_approval_level": a.required_approval_level,
                "idempotency_key": a.idempotency_key,
                "status": a.status,
                "decided_by": a.decided_by,
                "decision_note": a.decision_note,
                "refund_id": a.refund_id,
                "created_at": a.created_at.isoformat() if a.created_at else None,
                "decided_at": a.decided_at.isoformat() if a.decided_at else None,
                "executed_at": a.executed_at.isoformat() if a.executed_at else None,
            }
            for a in items
        ],
    }


@router.post("/approvals/{approval_id}/decide")
def decide_approval(
    approval_id: str,
    body: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
):
    apr = db.query(ApprovalRequest).filter(ApprovalRequest.approval_id == approval_id).first()
    if not apr:
        raise HTTPException(status_code=404, detail="Approval request not found")

    if apr.status in ("EXECUTED", "REJECTED"):
        raise HTTPException(
            status_code=409,
            detail=f"Approval request is already in terminal state '{apr.status}'.",
        )

    apr.decided_by = body.decided_by
    apr.decision_note = body.decision_note
    apr.decided_at = _utcnow()

    if body.decision == "REJECT":
        apr.status = "REJECTED"
        log_audit_event(
            db,
            event_type="REFUND_REJECTED",
            entity_type="approval",
            entity_id=apr.approval_id,
            actor=body.decided_by,
            severity="warning",
            details={"order_id": apr.order_id, "note": body.decision_note},
        )
        db.commit()
        return {
            "success": True,
            "approval_id": apr.approval_id,
            "status": "REJECTED",
            "message": f"Approval {apr.approval_id} rejected. No financial action executed.",
        }

    # APPROVE -> APPROVED -> execute refund transactionally -> EXECUTED / FAILED
    apr.status = "APPROVED"
    log_audit_event(
        db,
        event_type="REFUND_APPROVED",
        entity_type="approval",
        entity_id=apr.approval_id,
        actor=body.decided_by,
        severity="info",
        details={"order_id": apr.order_id, "amount_rupees": round(apr.amount_paise / 100, 2)},
    )
    db.commit()

    exec_result = execute_refund(
        order_id=apr.order_id,
        amount_paise=apr.amount_paise,
        approval_confirmed=True,
        idempotency_key=apr.idempotency_key,
        db=db,
        approval_id=apr.approval_id,
        actor=body.decided_by,
        reason=apr.reason,
        enforce_eligibility=True,
    )
    db.refresh(apr)
    return {
        "success": exec_result.get("success", False),
        "approval_id": apr.approval_id,
        "status": apr.status,
        "execution": exec_result,
    }


@router.get("/traces")
def list_traces(
    status: str = "",
    search: str = "",
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(AgentExecutionTrace)
    if status:
        q = q.filter(AgentExecutionTrace.status == status)
    traces = q.order_by(AgentExecutionTrace.created_at.desc()).limit(limit).all()

    out = []
    for t in traces:
        if search.strip():
            s = search.strip().lower()
            if (
                s not in t.trace_id.lower()
                and s not in t.session_id.lower()
                and s not in (t.order_id or "").lower()
                and s not in t.user_request.lower()
            ):
                continue
        out.append({
            "trace_id": t.trace_id,
            "session_id": t.session_id,
            "order_id": t.order_id,
            "user_request": t.user_request,
            "retrieved_chunks": json.loads(t.retrieved_chunks_json or "[]"),
            "tool_calls": json.loads(t.tool_calls_json or "[]"),
            "retry_attempts": t.retry_attempts,
            "duration_ms": t.duration_ms,
            "input_tokens": t.input_tokens,
            "output_tokens": t.output_tokens,
            "total_tokens": (t.input_tokens or 0) + (t.output_tokens or 0),
            "cost_usd": t.cost_usd,
            "status": t.status,
            "escalation_reason": t.escalation_reason,
            "conflict_detected": t.conflict_detected,
            "grounding": json.loads(t.grounding_json or "{}"),
            "created_at": t.created_at.isoformat() if t.created_at else None,
        })
    return {"total": len(out), "items": out}


@router.get("/chaos/status")
def chaos_status(db: Session = Depends(get_db)):
    setting = db.query(AppSetting).filter(AppSetting.key == "chaos_mode_enabled").first()
    enabled = bool(setting and setting.value.lower() == "true")
    return {
        "enabled": enabled,
        "scenarios": [
            {
                "id": "503",
                "order_id": "ORD-CHAOS-503",
                "name": "Transient HTTP 503 Recovery",
                "description": "Fails on attempts 1 & 2 with HTTP 503, applies exponential backoff, recovers on attempt 3.",
            },
            {
                "id": "partial",
                "order_id": "ORD-CHAOS-PARTIAL",
                "name": "Partial Failure & Shipment Compensation",
                "description": "Cancels shipment, simulates refund gateway HTTP 504 timeout, verifies no duplicate refund exists, reverts shipment to pending, and escalates.",
            },
        ],
    }


@router.post("/chaos/run")
def run_chaos_scenario(body: ChaosRunRequest, db: Session = Depends(get_db)):
    if body.scenario == "503":
        return execute_chaos_503_scenario("ORD-CHAOS-503", db)
    return execute_chaos_partial_failure_scenario("ORD-CHAOS-PARTIAL", db)
