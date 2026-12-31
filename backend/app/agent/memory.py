import json
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session

from app.database.models import Conversation, Message


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_or_create_conversation(db: Session, session_id: str, title: str | None = None) -> Conversation:
    conv = db.query(Conversation).filter(Conversation.session_id == session_id).first()
    if not conv:
        conv = Conversation(
            session_id=session_id,
            title=title or "New Support Conversation",
            active_order_id=None,
            is_saved=False,
        )
        db.add(conv)
        db.commit()
        db.refresh(conv)
    return conv


def set_active_order(db: Session, session_id: str, order_id: str | None) -> None:
    conv = get_or_create_conversation(db, session_id)
    conv.active_order_id = order_id
    conv.updated_at = _utcnow()
    db.commit()


def get_active_order(db: Session, session_id: str) -> Optional[str]:
    conv = db.query(Conversation).filter(Conversation.session_id == session_id).first()
    return conv.active_order_id if conv else None


def append_message(
    db: Session,
    session_id: str,
    role: str,
    content: str,
    citations: list[str] | None = None,
    escalated: bool = False,
    conflict_detected: bool = False,
    metadata: dict | None = None,
) -> Message:
    conv = get_or_create_conversation(db, session_id)
    # Set meaningful title from the first user message
    if role == "user" and conv.title == "New Support Conversation" and content.strip():
        conv.title = content.strip()[:72] + ("..." if len(content.strip()) > 72 else "")

    msg = Message(
        conversation_id=conv.id,
        role=role,
        content=content,
        citations_json=json.dumps(citations or []),
        escalated=escalated,
        conflict_detected=conflict_detected,
        metadata_json=json.dumps(metadata or {}),
    )
    conv.updated_at = _utcnow()
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def get_conversation_history(db: Session, session_id: str, limit: int = 30) -> list[dict]:
    conv = db.query(Conversation).filter(Conversation.session_id == session_id).first()
    if not conv:
        return []
    msgs = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.id.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "citations": json.loads(m.citations_json or "[]"),
            "escalated": m.escalated,
            "conflict_detected": m.conflict_detected,
            "metadata": json.loads(m.metadata_json or "{}"),
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in msgs
    ]


def clear_conversation(db: Session, session_id: str) -> None:
    conv = db.query(Conversation).filter(Conversation.session_id == session_id).first()
    if conv:
        db.query(Message).filter(Message.conversation_id == conv.id).delete()
        conv.active_order_id = None
        conv.title = "New Support Conversation"
        conv.updated_at = _utcnow()
        db.commit()
