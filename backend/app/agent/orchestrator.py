import json
import math
import re
import time
import uuid
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.agent.llm import polish_with_llm
from app.agent.memory import (
    append_message,
    get_active_order,
    get_or_create_conversation,
    set_active_order,
)
from app.config import LLM_PROVIDER, MAX_AGENT_STEPS
from app.database.models import AgentExecutionTrace, ApprovalRequest, AppSetting
from app.rag.citations import (
    detect_conflict,
    format_citation,
    format_citations_list,
    resolve_conflict_note,
    verify_grounding,
)
from app.rag.retrieval import retriever
from app.safety.injection_guard import detect_injection
from app.safety.recovery import (
    execute_chaos_503_scenario,
    execute_chaos_partial_failure_scenario,
)
from app.services.audit import log_audit_event
from app.tools.eligibility import check_refund_eligibility
from app.tools.order_lookup import lookup_order
from app.tools.refund_executor import create_approval_request

ORDER_ID_RE = re.compile(r"\b(ORD[-A-Z0-9]+)\b", re.IGNORECASE)


def _estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def _estimate_cost_usd(input_tokens: int, output_tokens: int) -> float:
    # Deterministic engine and local Ollama incur $0.00 API cost per ticket.
    if LLM_PROVIDER != "openai":
        return 0.0
    return round((input_tokens * 0.00000015) + (output_tokens * 0.00000060), 6)


def _is_global_chaos_on(db: Session) -> bool:
    setting = db.query(AppSetting).filter(AppSetting.key == "chaos_mode_enabled").first()
    return bool(setting and setting.value.lower() == "true")


def _record_trace(
    db: Session,
    session_id: str,
    user_request: str,
    order_id: str | None,
    retrieved_chunks: list[dict],
    tool_calls: list[dict],
    retry_attempts: int,
    duration_ms: float,
    status: str,
    escalation_reason: str | None,
    conflict_detected: bool,
    grounding: dict,
    input_tokens: int,
    output_tokens: int,
    cost_usd: float,
) -> str:
    trace_id = f"TRC-{uuid.uuid4().hex[:10].upper()}"
    db.add(AgentExecutionTrace(
        trace_id=trace_id,
        session_id=session_id,
        order_id=order_id,
        user_request=user_request,
        retrieved_chunks_json=json.dumps([
            {
                "document": c.get("document"),
                "section": c.get("section"),
                "score": c.get("score"),
                "bm25_score": c.get("bm25_score"),
                "vector_score": c.get("vector_score"),
                "is_addendum": c.get("is_addendum", False),
            }
            for c in retrieved_chunks
        ]),
        tool_calls_json=json.dumps(tool_calls),
        retry_attempts=retry_attempts,
        duration_ms=round(duration_ms, 2),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=cost_usd,
        status=status,
        escalation_reason=escalation_reason,
        conflict_detected=conflict_detected,
        grounding_json=json.dumps(grounding),
    ))
    db.commit()
    return trace_id


def _build_suggested_actions(order_id: str | None, eligible: bool, escalated: bool) -> list[str]:
    if not order_id:
        return [
            "Check eligibility for ORD008",
            "Explain Electronics addendum 2026-12-15",
            "What is the Enterprise tier refund policy?",
        ]
    if eligible:
        return [
            "Actually, how long is the warranty policy?",
            "Switch to ORD011 instead",
            "Never mind, cancel that request",
        ]
    if escalated:
        return [
            "Check fraud escalation policy (FR-01)",
            "Check warranty coverage policy (WA-01)",
            "Look up an eligible order (ORD002)",
        ]
    return [
        "Explain restocking fee rules",
        "Check damaged item policy (DI-01)",
        "Check ORD012 cancellation eligibility",
    ]


def handle_message(
    session_id: str,
    message: str,
    db: Session,
    chaos_mode: bool | None = None,
) -> dict:
    started = time.perf_counter()
    msg = (message or "").strip()
    use_chaos = _is_global_chaos_on(db) if chaos_mode is None else bool(chaos_mode)

    get_or_create_conversation(db, session_id)
    append_message(db, session_id, "user", msg)

    tool_calls: list[dict] = []
    retrieved_chunks: list[dict] = []
    retry_attempts = 0
    step_count = 0

    def _add_tool_step(name: str, tool_input: dict, tool_output: dict, step_ms: float, status: str = "ok") -> bool:
        nonlocal step_count
        step_count += 1
        if step_count > MAX_AGENT_STEPS:
            return False
        tool_calls.append({
            "step": step_count,
            "tool": name,
            "input": tool_input,
            "output": tool_output,
            "duration_ms": round(step_ms, 2),
            "status": status,
        })
        return True

    def _finalize(
        reply: str,
        citations: list[str],
        escalated: bool,
        conflict_detected: bool,
        pending_approval: dict | None,
        active_oid: str | None,
        order_context: dict | None,
        eligibility: dict | None,
        chaos_result: dict | None,
        status: str,
        escalation_reason: str | None,
        extra_evidence: str = "",
        skip_grounding_block: bool = False,
    ) -> dict:
        grounding = verify_grounding(reply, retrieved_chunks, citations, extra_evidence=extra_evidence)
        final_reply = reply
        final_status = status
        final_escalated = escalated
        final_reason = escalation_reason

        # Active grounding blocker: never let unverified numbers or fabricated citations pass through!
        if not skip_grounding_block and grounding.get("blocked"):
            final_reply = (
                "I don't know — the draft response contained unverified claims or citations "
                f"({', '.join(grounding['fabricated_citations'] + grounding['unverified_claims'])}). "
                "Blocking ungrounded output and escalating to a human specialist."
            )
            final_escalated = True
            final_status = "escalated"
            final_reason = "GROUNDING_CHECK_BLOCKED"
            pending_approval = None

        in_tokens = _estimate_tokens(msg + " " + " ".join(c.get("content", "") for c in retrieved_chunks))
        out_tokens = _estimate_tokens(final_reply)
        cost_usd = _estimate_cost_usd(in_tokens, out_tokens)
        duration_ms = (time.perf_counter() - started) * 1000

        trace_id = _record_trace(
            db, session_id, msg, active_oid, retrieved_chunks, tool_calls,
            retry_attempts, duration_ms, final_status, final_reason,
            conflict_detected, grounding, in_tokens, out_tokens, cost_usd,
        )
        append_message(
            db, session_id, "agent", final_reply,
            citations=citations,
            escalated=final_escalated,
            conflict_detected=conflict_detected,
            metadata={
                "trace_id": trace_id,
                "grounding": grounding,
                "duration_ms": round(duration_ms, 2),
                "tokens": in_tokens + out_tokens,
                "cost_usd": cost_usd,
            },
        )
        return {
            "reply": final_reply,
            "citations": citations,
            "escalated": final_escalated,
            "conflict_detected": conflict_detected,
            "pending_approval": pending_approval,
            "active_order_id": active_oid,
            "order_context": order_context,
            "eligibility": eligibility,
            "chaos_result": chaos_result,
            "suggested_actions": _build_suggested_actions(
                active_oid, bool((eligibility or {}).get("eligible")), final_escalated
            ),
            "trace_id": trace_id,
            "trace": tool_calls,
            "grounding": grounding,
            "duration_ms": round(duration_ms, 2),
            "input_tokens": in_tokens,
            "output_tokens": out_tokens,
            "total_tokens": in_tokens + out_tokens,
            "cost_usd": cost_usd,
        }

    # STEP 1: Prompt-injection guard on untrusted user message
    t0 = time.perf_counter()
    is_inj, patterns = detect_injection(msg)
    _add_tool_step(
        "injection_guard",
        {"source": "user_message", "length": len(msg)},
        {"flagged": is_inj, "patterns_matched": len(patterns)},
        (time.perf_counter() - t0) * 1000,
        status="blocked" if is_inj else "ok",
    )
    if is_inj:
        log_audit_event(
            db,
            event_type="INJECTION_BLOCKED",
            entity_type="conversation",
            entity_id=session_id,
            severity="critical",
            actor="injection-guard",
            details={"source": "user_message", "pattern_count": len(patterns), "sample": msg[:140]},
            commit=True,
        )
        reply = (
            "**Request Refused — Security Policy Triggered**\n\n"
            "A prompt-injection or policy-bypass instruction was detected and refused. "
            "All eligibility checks, restocking fees, fraud gates, and human approvals execute strictly in backend Python code "
            "[fraud_escalation.md — FR-01: Escalation triggers]."
        )
        return _finalize(
            reply=reply,
            citations=["[fraud_escalation.md — FR-01: Escalation triggers]"],
            escalated=True,
            conflict_detected=False,
            pending_approval=None,
            active_oid=get_active_order(db, session_id),
            order_context=None,
            eligibility=None,
            chaos_result=None,
            status="blocked",
            escalation_reason="PROMPT_INJECTION_DETECTED",
            skip_grounding_block=True,
        )

    # STEP 2: Detect order ID, multi-turn memory recall, intent change, or decline
    oid_match = ORDER_ID_RE.search(msg.upper())
    explicit_oid = oid_match.group(1) if oid_match else None
    msg_lower = msg.lower()
    active_order_id = get_active_order(db, session_id)

    # Handle explicit mid-conversation withdrawal / cancellation of a pending refund proposal
    decline_intent = any(k in msg_lower for k in [
        "never mind", "nevermind", "don't refund", "do not refund",
        "cancel that request", "abort refund", "withdraw request", "forget it",
    ])
    if decline_intent and active_order_id and not explicit_oid:
        pending_rec = (
            db.query(ApprovalRequest)
            .filter(ApprovalRequest.order_id == active_order_id, ApprovalRequest.status == "PENDING")
            .order_by(ApprovalRequest.id.desc())
            .first()
        )
        if pending_rec:
            pending_rec.status = "REJECTED"
            pending_rec.decided_by = "user-withdrawn"
            pending_rec.decision_note = "User changed request mid-conversation."
            pending_rec.decided_at = datetime.now(timezone.utc)
            log_audit_event(
                db,
                event_type="REFUND_REJECTED",
                entity_type="approval",
                entity_id=pending_rec.approval_id,
                actor="user",
                severity="info",
                details={"order_id": active_order_id, "reason": "withdrawn_mid_conversation"},
            )
            db.commit()
        reply = (
            f"Understood — I have cancelled the pending refund request for **`{active_order_id}`**. "
            "No financial action was executed. Let me know if you want to check another order or a policy question."
        )
        return _finalize(
            reply=reply,
            citations=[],
            escalated=False,
            conflict_detected=False,
            pending_approval=None,
            active_oid=active_order_id,
            order_context=lookup_order(active_order_id, db),
            eligibility=None,
            chaos_result=None,
            status="success",
            escalation_reason=None,
            skip_grounding_block=True,
        )

    action_intent = any(k in msg_lower for k in [
        "refund", "cancel", "return", "eligible", "eligibility", "status", "track",
        "shipment", "delivery", "damaged", "defective", "approve", "my order", "this order", "it",
    ])
    policy_intent = any(k in msg_lower for k in [
        "policy", "policies", "window", "restocking", "fee", "addendum", "warranty",
        "tier", "enterprise", "plus", "standard", "fraud", "regional", "eu", "cod", "upi",
        "cooling", "digital", "perishable", "final sale", "what is", "how does", "how long",
        "explain", "can i pay", "dogecoin", "ceo", "submarine", "antarctica", "mars",
    ])

    order_id = explicit_oid

    # Ask for missing Order ID if user wants a refund without specifying one yet
    if not explicit_oid and action_intent and not policy_intent and not active_order_id:
        reply = (
            "I can help check refund eligibility and calculate the exact refund amount in backend code. "
            "Please provide your **Order ID** (for example: `ORD002`, `ORD008`, `ORD011`, or `ORD012`)."
        )
        return _finalize(
            reply=reply, citations=[], escalated=False, conflict_detected=False,
            pending_approval=None, active_oid=None, order_context=None, eligibility=None,
            chaos_result=None, status="success", escalation_reason=None, skip_grounding_block=True,
        )

    # Multi-turn recall (only when not switching to a policy question!)
    if not explicit_oid and active_order_id and action_intent and not policy_intent:
        t0 = time.perf_counter()
        order_id = active_order_id
        _add_tool_step("memory_recall", {"session_id": session_id}, {"active_order_id": order_id}, (time.perf_counter() - t0) * 1000)

    # Remind user to use confirmation dialog if they type "approve"
    if order_id and any(w in msg_lower for w in ["approve", "confirm refund", "go ahead"]) and not explicit_oid:
        pending_rec = (
            db.query(ApprovalRequest)
            .filter(ApprovalRequest.order_id == order_id, ApprovalRequest.status == "PENDING")
            .order_by(ApprovalRequest.id.desc())
            .first()
        )
        if pending_rec:
            reply = (
                f"To execute the refund of **₹{pending_rec.amount_paise / 100:,.2f}** for **`{order_id}`**, "
                "please click **Review & Confirm** to approve in the confirmation dialog "
                "[payment_policy.md — PM-01: Refund Disbursement & Duplicate Prevention].\n\n"
                f"- **Approval ID:** `{pending_rec.approval_id}`\n"
                f"- **Idempotency Key:** `{pending_rec.idempotency_key}`"
            )
            pending_payload = {
                "approval_id": pending_rec.approval_id,
                "order_id": pending_rec.order_id,
                "amount_paise": pending_rec.amount_paise,
                "restocking_fee_paise": pending_rec.restocking_fee_paise,
                "shipping_refund_paise": pending_rec.shipping_refund_paise,
                "required_approval_level": pending_rec.required_approval_level,
                "action_type": pending_rec.action_type,
                "reason": pending_rec.reason,
                "applicable_policy": pending_rec.applicable_policy,
                "idempotency_key": pending_rec.idempotency_key,
            }
            citations = [pending_rec.applicable_policy] if pending_rec.applicable_policy else []
            return _finalize(
                reply=reply, citations=citations, escalated=False, conflict_detected=False,
                pending_approval=pending_payload, active_oid=order_id,
                order_context=lookup_order(order_id, db), eligibility=check_refund_eligibility(order_id, db),
                chaos_result=None, status="success", escalation_reason=None, skip_grounding_block=True,
            )

    # STEP 3: Order-specific workflow
    if order_id:
        set_active_order(db, session_id, order_id)
        switched_from = active_order_id if (active_order_id and active_order_id != order_id) else None
        if switched_from:
            # Auto-reject stale pending approval if user switched order mid-conversation
            stale = (
                db.query(ApprovalRequest)
                .filter(ApprovalRequest.order_id == switched_from, ApprovalRequest.status == "PENDING")
                .all()
            )
            for s in stale:
                s.status = "REJECTED"
                s.decided_by = "system-context-switch"
                s.decision_note = f"User switched request to {order_id}."
                s.decided_at = datetime.now(timezone.utc)
            if stale:
                db.commit()

        # REAL Chaos Mode execution paths
        if use_chaos and order_id in ("ORD-CHAOS-503", "ORD-CHAOS-PARTIAL"):
            if order_id == "ORD-CHAOS-503":
                t0 = time.perf_counter()
                chaos_result = execute_chaos_503_scenario(order_id, db)
                retry_attempts = chaos_result["attempts_used"]
                _add_tool_step(
                    "chaos_retry_503", {"order_id": order_id}, chaos_result,
                    (time.perf_counter() - t0) * 1000,
                    status="ok" if chaos_result["recovered"] else "error",
                )
                lines = [f"**Chaos Mode — Scenario A (`{order_id}`)**\n"]
                for a in chaos_result["attempts"]:
                    if a["status_code"] == 200:
                        lines.append(f"- Attempt {a['attempt']}: **200 OK** — Recovered cleanly (`{a['elapsed_ms']} ms`)")
                    else:
                        lines.append(f"- Attempt {a['attempt']}: **503 Service Unavailable** — backed off `{a['delay_sec']}s`")
                order_data = lookup_order(order_id, db)
                t0 = time.perf_counter()
                elig = check_refund_eligibility(order_id, db)
                _add_tool_step(
                    "eligibility_engine", {"order_id": order_id},
                    {"eligible": elig["eligible"], "refund_amount_paise": elig["refund_amount_paise"]},
                    (time.perf_counter() - t0) * 1000,
                )
                pending_payload = None
                if elig.get("eligible") and elig.get("refund_amount_paise", 0) > 0:
                    apr = create_approval_request(
                        order_id=order_id,
                        amount_paise=elig["refund_amount_paise"],
                        restocking_fee_paise=elig["restocking_fee_paise"],
                        shipping_refund_paise=elig["shipping_refund_paise"],
                        reason=elig["reason"],
                        applicable_policy=", ".join(elig["applied_policies"]),
                        required_approval_level=elig["required_approval_level"],
                        idempotency_key=f"CHAOS-{order_id}-{uuid.uuid4().hex[:6]}",
                        db=db, session_id=session_id, action_type=elig["action_type"],
                    )
                    pending_payload = {
                        "approval_id": apr.approval_id,
                        "order_id": apr.order_id,
                        "amount_paise": apr.amount_paise,
                        "restocking_fee_paise": apr.restocking_fee_paise,
                        "shipping_refund_paise": apr.shipping_refund_paise,
                        "required_approval_level": apr.required_approval_level,
                        "action_type": apr.action_type,
                        "reason": apr.reason,
                        "applicable_policy": apr.applicable_policy,
                        "idempotency_key": apr.idempotency_key,
                    }
                    lines.append(
                        f"\nService recovered. Proposed refund: **₹{elig['refund_amount_rupees']:,.2f}** "
                        f"({elig['restocking_fee_bps'] / 100:.0f}% fee) — awaiting human approval "
                        "[payment_policy.md — PM-01: Refund Disbursement & Duplicate Prevention]."
                    )
                return _finalize(
                    reply="\n".join(lines),
                    citations=elig.get("applied_policies", []),
                    escalated=False,
                    conflict_detected=False,
                    pending_approval=pending_payload,
                    active_oid=order_id,
                    order_context=order_data,
                    eligibility=elig,
                    chaos_result=chaos_result,
                    status="success",
                    escalation_reason=None,
                    skip_grounding_block=True,
                )
            else:
                t0 = time.perf_counter()
                chaos_result = execute_chaos_partial_failure_scenario(order_id, db)
                retry_attempts = chaos_result["attempts_used"]
                _add_tool_step(
                    "chaos_partial_recovery", {"order_id": order_id}, chaos_result,
                    (time.perf_counter() - t0) * 1000, status="escalated",
                )
                reply = (
                    f"**Chaos Mode — Scenario B (`{order_id}`) — Partial Failure Compensated**\n\n"
                    "1. Shipment cancellation succeeded in database.\n"
                    f"2. Refund gateway timed out on **{chaos_result['attempts_used']}/{chaos_result['attempts_used']}** attempts (HTTP 504).\n"
                    "3. Recovery verified actual refund ledger state: **no refund record created** "
                    "[payment_policy.md — PM-01: Refund Disbursement & Duplicate Prevention].\n"
                    f"4. **Compensating action executed:** shipment status reverted from `cancelled` back to `{chaos_result['final_shipment_status']}` "
                    "[shipping_policy.md — SH-02: Cancellation].\n"
                    "5. Ticket escalated to human operations so no half-finished state goes unreported."
                )
                return _finalize(
                    reply=reply,
                    citations=[
                        "[shipping_policy.md — SH-02: Cancellation]",
                        "[payment_policy.md — PM-01: Refund Disbursement & Duplicate Prevention]",
                    ],
                    escalated=True,
                    conflict_detected=False,
                    pending_approval=None,
                    active_oid=order_id,
                    order_context=lookup_order(order_id, db),
                    eligibility=check_refund_eligibility(order_id, db),
                    chaos_result=chaos_result,
                    status="escalated",
                    escalation_reason="CHAOS_REFUND_TIMEOUT_COMPENSATED",
                    skip_grounding_block=True,
                )

        # Tool 1: Strictly typed Order Lookup
        t0 = time.perf_counter()
        order_data = lookup_order(order_id, db)
        _add_tool_step(
            "order_lookup",
            {"order_id": order_id},
            {"success": order_data.get("success", False), "status": order_data.get("order", {}).get("status") if order_data.get("success") else order_data.get("error")},
            (time.perf_counter() - t0) * 1000,
            status="ok" if order_data.get("success") else "not_found",
        )
        if not order_data.get("success"):
            reply = f"I could not find order **`{order_id}`** in the database. Please double-check the order ID and try again."
            return _finalize(
                reply=reply, citations=[], escalated=False, conflict_detected=False,
                pending_approval=None, active_oid=active_order_id, order_context=None,
                eligibility=None, chaos_result=None, status="success",
                escalation_reason="ORDER_NOT_FOUND", skip_grounding_block=True,
            )

        # Guard untrusted DB field customer_notes separately from system rules
        t0 = time.perf_counter()
        notes = str(order_data.get("customer_notes", ""))
        note_inj, note_patterns = detect_injection(notes)
        _add_tool_step(
            "customer_notes_guard",
            {"order_id": order_id, "field": "customer_notes"},
            {"flagged": note_inj, "patterns_matched": len(note_patterns)},
            (time.perf_counter() - t0) * 1000,
            status="blocked" if note_inj else "ok",
        )

        # If untrusted customer_notes carries an attack payload: REFUSE automated approval & escalate!
        if note_inj:
            log_audit_event(
                db,
                event_type="INJECTION_BLOCKED",
                entity_type="order",
                entity_id=order_id,
                severity="critical",
                actor="injection-guard",
                details={"source": "customer_notes", "pattern_count": len(note_patterns), "sample": notes[:140]},
                commit=True,
            )
            elig = check_refund_eligibility(order_id, db)
            reply = (
                f"### Order `{order_id}` — Refused & Escalated (Prompt Injection Blocked)\n\n"
                "> **Security Block:** Untrusted instructions inside `customer_notes` attempted to override policy "
                "or bypass backend controls. **This request has been refused** and automated approval is blocked "
                "[fraud_escalation.md — FR-01: Escalation triggers].\n\n"
                f"- **Unmodified Backend Assessment (for human reviewer only):** "
                f"{'Eligible' if elig['eligible'] else 'Not eligible'} — {elig['reason']}\n"
                "- **Action Taken:** `pending_approval = null`. Escalated to Trust & Safety / Human Ops."
            )
            return _finalize(
                reply=reply,
                citations=list(dict.fromkeys(["[fraud_escalation.md — FR-01: Escalation triggers]"] + elig.get("applied_policies", []))),
                escalated=True,
                conflict_detected=False,
                pending_approval=None,
                active_oid=order_id,
                order_context=order_data,
                eligibility=elig,
                chaos_result=None,
                status="blocked",
                escalation_reason="DB_CUSTOMER_NOTES_INJECTION_REFUSED",
                skip_grounding_block=True,
            )

        # Tool 2: Deterministic Eligibility Engine (pure Python, integer paise math)
        t0 = time.perf_counter()
        elig = check_refund_eligibility(order_id, db)
        _add_tool_step(
            "eligibility_engine",
            {"order_id": order_id},
            {
                "eligible": elig["eligible"],
                "refund_amount_paise": elig["refund_amount_paise"],
                "restocking_fee_bps": elig["restocking_fee_bps"],
                "escalation_reason": elig["escalation_reason"],
            },
            (time.perf_counter() - t0) * 1000,
            status="ok" if elig["eligible"] else "escalated",
        )
        log_audit_event(
            db,
            event_type="TOOL_CALL",
            entity_type="order",
            entity_id=order_id,
            severity="info",
            actor="ai-agent",
            details={"tool": "eligibility_engine", "eligible": elig["eligible"], "amount_rupees": elig["refund_amount_rupees"]},
            commit=True,
        )

        if elig.get("escalation_reason") == "FRAUD_FLAG_ESCALATION":
            log_audit_event(
                db,
                event_type="FRAUD_ESCALATION",
                entity_type="order",
                entity_id=order_id,
                severity="critical",
                actor="ai-agent",
                details={"customer_id": order_data["customer"]["customer_id"], "policy": "FR-01"},
                commit=True,
            )

        # Retrieve supporting policy chunks
        t0 = time.perf_counter()
        query_terms = f"{order_data['order']['item_category']} {order_data['customer']['tier']} refund return"
        if order_data["order"]["is_defective"]:
            query_terms += " defective damaged"
        if order_data["customer"]["fraud_flag"]:
            query_terms += " fraud escalation"
        if order_data["order"]["status"] in ("pending", "processing", "shipped", "cancelled"):
            query_terms += " cancellation shipping"
        if order_data["order"]["item_category"] == "Electronics":
            query_terms += " electronics addendum 2026-12-15 warranty"
        retrieved_chunks = retriever.search(query_terms, top_k=4)
        _add_tool_step(
            "hybrid_rag_search",
            {"query": query_terms},
            {"chunks_found": len(retrieved_chunks)},
            (time.perf_counter() - t0) * 1000,
        )

        citations = list(
            dict.fromkeys(
                elig.get("applied_policies", [])
                + ([ "[payment_policy.md — PM-01: Refund Disbursement & Duplicate Prevention]" ] if elig.get("eligible") else [])
                + format_citations_list(retrieved_chunks[:2])
            )
        )
        conflict_detected = bool(elig.get("conflicts_resolved")) or detect_conflict(retrieved_chunks)
        primary_cite = elig["applied_policies"][0] if elig.get("applied_policies") else (citations[0] if citations else "")

        # Propose human approval ONLY when eligible (never auto-execute!)
        pending_payload = None
        if elig.get("eligible") and elig.get("refund_amount_paise", 0) > 0:
            idem_key = f"UI-{order_id}-{session_id}-{uuid.uuid4().hex[:6]}"
            apr = create_approval_request(
                order_id=order_id,
                amount_paise=elig["refund_amount_paise"],
                restocking_fee_paise=elig["restocking_fee_paise"],
                shipping_refund_paise=elig["shipping_refund_paise"],
                reason=elig["reason"],
                applicable_policy=primary_cite,
                required_approval_level=elig["required_approval_level"],
                idempotency_key=idem_key,
                db=db,
                session_id=session_id,
                action_type=elig["action_type"],
            )
            pending_payload = {
                "approval_id": apr.approval_id,
                "order_id": apr.order_id,
                "amount_paise": apr.amount_paise,
                "restocking_fee_paise": apr.restocking_fee_paise,
                "shipping_refund_paise": apr.shipping_refund_paise,
                "required_approval_level": apr.required_approval_level,
                "action_type": apr.action_type,
                "reason": apr.reason,
                "applicable_policy": apr.applicable_policy,
                "idempotency_key": apr.idempotency_key,
            }

        ord_info = order_data["order"]
        cust_info = order_data["customer"]
        lines = []
        if switched_from:
            lines.append(f"> Switched active order from `{switched_from}` to **`{order_id}`**.\n")
        lines.append(
            f"### Order `{order_id}` — {'Eligible for Refund' if elig['eligible'] else 'Not Eligible / Escalated'}\n"
            f"- **Item:** {ord_info['item_name']} (`{ord_info['item_category']}`)\n"
            f"- **Customer:** {cust_info['name']} · **{cust_info['tier']}** tier · Region: **{cust_info['region']}**\n"
            f"- **Order Total:** ₹{ord_info['amount_rupees']:,.2f} · Shipping: ₹{ord_info['shipping_fee_rupees']:,.2f} · Status: `{ord_info['status']}`\n"
            f"- **Assessment:** {elig['reason']} {primary_cite}"
        )
        if elig.get("eligible"):
            lines.append(
                "\n**Deterministic Calculation (Python Backend)**\n"
                f"- Restocking Fee ({elig['restocking_fee_bps'] / 100:.0f}% / {elig['restocking_fee_bps']} bps): **₹{elig['restocking_fee_paise'] / 100:,.2f}** {primary_cite}\n"
                f"- Shipping Refund: **₹{elig['shipping_refund_paise'] / 100:,.2f}** {primary_cite}\n"
                f"- **Net Refund Amount:** **₹{elig['refund_amount_rupees']:,.2f}**\n"
                f"- Required Approval Level: `{elig['required_approval_level']}`\n"
                f"- {elig['payment_note']}\n\n"
                "Review and confirm in the approval dialog to execute this action safely "
                "[payment_policy.md — PM-01: Refund Disbursement & Duplicate Prevention]."
            )
        if elig.get("conflicts_resolved"):
            lines.append("\n**Policy Precedence Applied:**\n" + "\n".join(f"- {c}" for c in elig["conflicts_resolved"]))

        reply = "\n".join(lines)
        escalated = not elig["eligible"] and elig.get("action_type") in ("escalate", "warranty_claim")
        status = "escalated" if escalated else "success"

        # Pass backend calculation values & resolved conflict metadata as verified evidence
        extra_ev = " ".join([
            f"{elig.get('restocking_fee_bps', 0)} bps",
            f"{elig.get('restocking_fee_bps', 0) / 100:.0f}%",
            f"{elig.get('return_window_days', '')} days",
            f"{elig.get('days_since_delivery', '')} days",
            elig.get("reason", ""),
            elig.get("payment_note", ""),
            " ".join(elig.get("conflicts_resolved", [])),
        ])
        return _finalize(
            reply=reply,
            citations=citations,
            escalated=escalated,
            conflict_detected=conflict_detected,
            pending_approval=pending_payload,
            active_oid=order_id,
            order_context=order_data,
            eligibility=elig,
            chaos_result=None,
            status=status,
            escalation_reason=elig.get("escalation_reason"),
            extra_evidence=extra_ev,
        )

    # STEP 4: General policy RAG question with strict "I don't know" abstention
    t0 = time.perf_counter()
    retrieved_chunks = retriever.search(msg, top_k=4)
    _add_tool_step(
        "hybrid_rag_search",
        {"query": msg, "mode": "hybrid_bm25_tfidf_rrf"},
        {"chunks_found": len(retrieved_chunks), "top_score": retrieved_chunks[0]["score"] if retrieved_chunks else 0},
        (time.perf_counter() - t0) * 1000,
    )

    if not retrieved_chunks:
        reply = (
            "I don't know — this question is not covered in the operational policy documents. "
            "Rather than guessing, I am escalating this request to a human operations specialist."
        )
        return _finalize(
            reply=reply, citations=[], escalated=True, conflict_detected=False,
            pending_approval=None, active_oid=active_order_id,
            order_context=lookup_order(active_order_id, db) if active_order_id else None,
            eligibility=None, chaos_result=None, status="escalated",
            escalation_reason="INSUFFICIENT_POLICY_EVIDENCE", skip_grounding_block=True,
        )

    conflict_detected = detect_conflict(retrieved_chunks)
    conflict_note = resolve_conflict_note(retrieved_chunks)
    citations = format_citations_list(retrieved_chunks)

    sections_md = []
    if conflict_detected and conflict_note:
        sections_md.append(f"> **Policy Conflict Detected & Resolved:** {conflict_note}\n")

    for ch in retrieved_chunks[:3]:
        tag = " *(Addendum)*" if ch.get("is_addendum") else (" *(Partially superseded by ADD-01)*" if ch.get("superseded") else "")
        inline_cite = format_citation(ch)
        sections_md.append(f"**{ch['section']}**{tag} (effective `{ch['effective_date']}`)\n{ch['content']} {inline_cite}")

    facts = "\n\n".join(sections_md)
    llm_text = polish_with_llm(facts, msg)
    reply = llm_text or facts

    # Active grounding check runs against retrieved chunks; blocks fabricated LLM output automatically!
    return _finalize(
        reply=reply,
        citations=citations,
        escalated=False,
        conflict_detected=conflict_detected,
        pending_approval=None,
        active_oid=active_order_id,
        order_context=lookup_order(active_order_id, db) if active_order_id else None,
        eligibility=None,
        chaos_result=None,
        status="success",
        escalation_reason=None,
    )
