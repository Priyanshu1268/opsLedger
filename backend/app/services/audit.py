import json
import uuid
from sqlalchemy.orm import Session
from app.database.models import AuditLog


def log_audit_event(
    db: Session,
    event_type: str,
    entity_type: str,
    entity_id: str | None,
    details: dict | None = None,
    severity: str = "info",
    actor: str = "system",
    commit: bool = False,
) -> AuditLog:
    entry = AuditLog(
        event_id=f"AUD-{uuid.uuid4().hex[:10].upper()}",
        event_type=event_type,
        severity=severity,
        actor=actor,
        entity_type=entity_type,
        entity_id=entity_id,
        details_json=json.dumps(details or {}),
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    return entry
