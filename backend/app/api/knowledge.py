import json
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.agent.llm import llm_status
from app.config import APP_ENV, APP_VERSION, DATABASE_URL, MAX_AGENT_STEPS, POLICY_REFERENCE_DATE
from app.database.db import get_db
from app.database.models import AppSetting, AuditLog, EvaluationRun, PolicyDocument
from app.evaluation.runner import run_ablation_study, run_evals
from app.rag.citations import detect_conflict, format_citations_list, resolve_conflict_note
from app.rag.ingestion import POLICY_METADATA
from app.rag.retrieval import retriever
from app.schemas.api_schemas import EvalRunRequest, SettingsUpdateRequest
from app.services.audit import log_audit_event

router = APIRouter(prefix="/api", tags=["Policies, Evaluations, Audit Logs & Settings"])


@router.get("/policies")
def list_policies(
    search: str = "",
    category: str = "",
    db: Session = Depends(get_db),
):
    docs = db.query(PolicyDocument).order_by(PolicyDocument.is_addendum.desc(), PolicyDocument.doc_id.asc()).all()
    categories = sorted({d.category for d in docs})

    out = []
    for d in docs:
        if category and d.category != category:
            continue
        if search.strip():
            s = search.strip().lower()
            if s not in d.filename.lower() and s not in d.title.lower() and s not in d.content.lower() and s not in d.doc_id.lower():
                continue
        meta = POLICY_METADATA.get(d.filename, {})
        sections = json.loads(d.sections_json or "[]")
        out.append({
            "doc_id": d.doc_id,
            "filename": d.filename,
            "title": d.title,
            "category": d.category,
            "effective_date": d.effective_date,
            "version": d.version,
            "is_addendum": d.is_addendum,
            "supersedes_doc": d.supersedes_doc,
            "conflicts_with": meta.get("conflicts_with", []),
            "content": d.content,
            "sections": sections,
            "has_superseded_sections": any(sec.get("superseded") for sec in sections),
        })
    return {"total": len(out), "categories": categories, "items": out}


@router.get("/policies/{filename}")
def get_policy(filename: str, db: Session = Depends(get_db)):
    doc = db.query(PolicyDocument).filter(PolicyDocument.filename == filename).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Policy document not found")
    meta = POLICY_METADATA.get(doc.filename, {})
    return {
        "doc_id": doc.doc_id,
        "filename": doc.filename,
        "title": doc.title,
        "category": doc.category,
        "effective_date": doc.effective_date,
        "version": doc.version,
        "is_addendum": doc.is_addendum,
        "supersedes_doc": doc.supersedes_doc,
        "conflicts_with": meta.get("conflicts_with", []),
        "content": doc.content,
        "sections": json.loads(doc.sections_json or "[]"),
    }


@router.get("/rag/search")
def rag_search(
    q: str,
    top_k: int = Query(default=4, ge=1, le=10),
    mode: str = Query(default="hybrid", pattern="^(hybrid|bm25|vector)$"),
):
    results = retriever.search(q, top_k=top_k, mode=mode)
    if not results:
        return {
            "query": q,
            "mode": mode,
            "answered": False,
            "message": "I don't know — this is not covered in the operational policy documents. Escalating to a human specialist.",
            "citations": [],
            "conflict_detected": False,
            "conflict_note": None,
            "chunks": [],
        }
    return {
        "query": q,
        "mode": mode,
        "answered": True,
        "citations": format_citations_list(results),
        "conflict_detected": detect_conflict(results),
        "conflict_note": resolve_conflict_note(results),
        "chunks": results,
    }


@router.get("/evaluations")
def list_evaluations(db: Session = Depends(get_db)):
    runs = db.query(EvaluationRun).order_by(EvaluationRun.id.desc()).limit(25).all()
    items = [
        {
            "run_id": r.run_id,
            "suite": r.suite,
            "total_cases": r.total_cases,
            "passed_cases": r.passed_cases,
            "failed_cases": r.failed_cases,
            "pass_rate": r.pass_rate,
            "group_scores": json.loads(r.group_scores_json or "{}"),
            "results": json.loads(r.results_json or "[]"),
            "duration_ms": r.duration_ms,
            "p50_ms": r.p50_ms,
            "p95_ms": r.p95_ms,
            "avg_tokens": r.avg_tokens,
            "avg_cost_usd": r.avg_cost_usd,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in runs
    ]
    return {"total": len(items), "latest": items[0] if items else None, "history": items}


@router.post("/evaluations/ablation")
def trigger_ablation_study(body: EvalRunRequest):
    return run_ablation_study(suite=body.suite)


@router.post("/evaluations/run")
def trigger_evaluation(body: EvalRunRequest, db: Session = Depends(get_db)):
    summary = run_evals(suite=body.suite, persist=True)
    log_audit_event(
        db,
        event_type="EVALUATION_RUN",
        entity_type="evaluation",
        entity_id=summary["run_id"],
        actor="ops-user",
        severity="info" if summary["failed_cases"] == 0 else "warning",
        details={
            "suite": summary["suite"],
            "passed": summary["passed_cases"],
            "total": summary["total_cases"],
            "pass_rate": summary["pass_rate"],
            "p95_ms": summary["p95_ms"],
        },
        commit=True,
    )
    return summary


@router.get("/audit-logs")
def list_audit_logs(
    event_type: str = "",
    severity: str = "",
    search: str = "",
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if event_type:
        q = q.filter(AuditLog.event_type == event_type)
    if severity:
        q = q.filter(AuditLog.severity == severity)
    logs = q.order_by(AuditLog.created_at.desc()).limit(limit).all()

    out = []
    for a in logs:
        if search.strip():
            s = search.strip().lower()
            if (
                s not in a.event_id.lower()
                and s not in a.event_type.lower()
                and s not in (a.entity_id or "").lower()
                and s not in a.actor.lower()
                and s not in a.details_json.lower()
            ):
                continue
        out.append({
            "event_id": a.event_id,
            "event_type": a.event_type,
            "severity": a.severity,
            "actor": a.actor,
            "entity_type": a.entity_type,
            "entity_id": a.entity_id,
            "details": json.loads(a.details_json or "{}"),
            "created_at": a.created_at.isoformat() if a.created_at else None,
        })
    event_types = sorted({a.event_type for a in db.query(AuditLog).all()})
    return {"total": len(out), "event_types": event_types, "items": out}


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    rows = {r.key: r.value for r in db.query(AppSetting).all()}
    db_healthy = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_healthy = False

    db_backend = "PostgreSQL" if "postgres" in DATABASE_URL else "SQLite (local WAL)"
    return {
        "settings": {
            "chaos_mode_enabled": rows.get("chaos_mode_enabled", "false").lower() == "true",
            "max_retry_attempts": int(rows.get("max_retry_attempts", "3")),
            "retry_base_delay_ms": int(rows.get("retry_base_delay_ms", "150")),
            "auto_escalate_fraud": rows.get("auto_escalate_fraud", "true").lower() == "true",
            "theme_default": rows.get("theme_default", "light"),
            "eval_suite_default": rows.get("eval_suite_default", "mandatory_15"),
        },
        "environment": {
            "app_env": APP_ENV,
            "app_version": APP_VERSION,
            "database_backend": db_backend,
            "database_healthy": db_healthy,
            "backend_healthy": True,
            "max_agent_steps": MAX_AGENT_STEPS,
            "policy_reference_date": POLICY_REFERENCE_DATE,
            "policies_loaded": len(retriever.chunks),
            "llm": llm_status(),
        },
    }


@router.patch("/settings")
def update_settings(body: SettingsUpdateRequest, db: Session = Depends(get_db)):
    updates = body.model_dump(exclude_none=True)
    for k, v in updates.items():
        val = str(v).lower() if isinstance(v, bool) else str(v)
        row = db.query(AppSetting).filter(AppSetting.key == k).first()
        if row:
            row.value = val
        else:
            db.add(AppSetting(key=k, value=val))
    log_audit_event(
        db,
        event_type="SETTINGS_UPDATED",
        entity_type="settings",
        entity_id="global",
        actor="ops-user",
        details=updates,
    )
    db.commit()
    return get_settings(db)
