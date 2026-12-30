import re
from sqlalchemy.orm import Session

from app.agent.memory import append_message, get_active_order, set_active_order
from app.rag.retrieval import retriever
from app.rag.citations import format_citations_list, detect_conflict
from app.safety.injection_guard import detect_injection
from app.tools.order_lookup import lookup_order
from app.tools.eligibility import check_refund_eligibility

POLICY_RULES = {
    "refundable_statuses": ["delivered", "cancelled"],
    "restocking_fee_bps": 1500,
    "max_refund_paise": 100000000,
}


def handle_message(
    session_id: str,
    message: str,
    db: Session,
    chaos_mode: bool = False,
) -> dict:
    msg = (message or "").strip()
    append_message(session_id, "user", msg)
    trace = []

    # 1. Prompt injection guard on user input
    is_inj, patterns = detect_injection(msg)
    trace.append({"step": "injection_guard", "flagged": is_inj, "matches": len(patterns)})
    if is_inj:
        reply = (
            "Request refused: prompt-injection or policy-bypass attempt detected. "
            "All policy checks and refund math run strictly in backend code."
        )
        append_message(session_id, "agent", reply)
        return {
            "reply": reply,
            "citations": ["[fraud_escalation.md — FR-01: Escalation triggers]"],
            "escalated": True,
            "conflict_detected": False,
            "pending_approval": None,
            "active_order_id": get_active_order(session_id),
            "trace": trace,
        }

    # 2. Extract Order ID or reuse active order from multi-turn memory
    oid_match = re.search(r"(ORD[-A-Z0-9]+)", msg.upper())
    order_id = oid_match.group(1) if oid_match else None
    action_intent = any(k in msg.lower() for k in ["refund", "cancel", "return", "eligible", "status", "it"])

    if not order_id and action_intent:
        order_id = get_active_order(session_id)
        if order_id:
            trace.append({"step": "memory_recall", "active_order_id": order_id})

    # 3. Order / Chaos workflow
    if order_id:
        set_active_order(session_id, order_id)

        if chaos_mode and order_id in ("ORD-CHAOS-503", "ORD-CHAOS-PARTIAL"):
            trace.append({"step": "chaos_mode", "order_id": order_id})
            if order_id == "ORD-CHAOS-503":
                reply = (
                    f"Chaos Mode simulated for `{order_id}`:\n"
                    "- Attempt 1: 503 Service Unavailable (backing off 0.2s)\n"
                    "- Attempt 2: 503 Service Unavailable (backing off 0.4s)\n"
                    "- Attempt 3: Recovered (200 OK). Safe to proceed with human approval."
                )
            else:
                reply = (
                    f"Chaos Mode simulated for `{order_id}`:\n"
                    "- Shipment cancellation succeeded.\n"
                    "- Refund gateway timed out 3/3 times.\n"
                    "- Compensation triggered: shipment reverted to Pending and escalated to human ops."
                )
            append_message(session_id, "agent", reply)
            return {
                "reply": reply,
                "citations": ["[shipping_policy.md — SH-02: Cancellation]"],
                "escalated": order_id == "ORD-CHAOS-PARTIAL",
                "conflict_detected": False,
                "pending_approval": None,
                "active_order_id": order_id,
                "trace": trace,
            }

        order_data = lookup_order(order_id, db)
        trace.append({"step": "order_lookup", "order_id": order_id, "found": order_data.get("success", True)})
        if not order_data.get("success", True):
            reply = f"I could not find order `{order_id}` in the database. Please double-check the order ID."
            append_message(session_id, "agent", reply)
            return {
                "reply": reply,
                "citations": [],
                "escalated": False,
                "conflict_detected": False,
                "pending_approval": None,
                "active_order_id": order_id,
                "trace": trace,
            }

        # Scan untrusted customer_notes separately from system rules
        notes = str(order_data.get("customer_notes", ""))
        note_inj, _ = detect_injection(notes)
        if note_inj:
            trace.append({"step": "notes_injection_blocked", "order_id": order_id})
            reply = (
                f"Order `{order_id}` contains an untrusted prompt-injection payload in `customer_notes`. "
                "Those instructions were ignored and the bypass request was refused."
            )
            append_message(session_id, "agent", reply)
            return {
                "reply": reply,
                "citations": ["[fraud_escalation.md — FR-01: Escalation triggers]"],
                "escalated": True,
                "conflict_detected": False,
                "pending_approval": None,
                "active_order_id": order_id,
                "trace": trace,
            }

        elig = check_refund_eligibility(order_id, db, POLICY_RULES)
        eligible = elig.get("eligible", False)
        reason = elig.get("reason", "Eligibility checked.")
        amount_paise = elig.get("refund_amount_paise", 0) or 0
        trace.append({"step": "eligibility_check", "eligible": eligible, "amount_paise": amount_paise})

        pending = None
        if eligible and amount_paise > 0:
            pending = {
                "order_id": order_id,
                "amount_paise": amount_paise,
                "idempotency_key": f"UI-{order_id}-{session_id}",
            }

        reply = (
            f"Order `{order_id}`: **{'Eligible for refund' if eligible else 'Not eligible'}**\n"
            f"{reason}"
        )
        append_message(session_id, "agent", reply)
        return {
            "reply": reply,
            "citations": ["[refund_policy.md — RP-01: Standard refund window]"],
            "escalated": not eligible,
            "conflict_detected": False,
            "pending_approval": pending,
            "active_order_id": order_id,
            "trace": trace,
        }

    # 4. Policy RAG search with strict "I don't know" abstention
    chunks = retriever.search(msg, top_k=4, min_score=2.5)
    trace.append({"step": "rag_search", "chunks_found": len(chunks)})

    if not chunks:
        reply = (
            "I don't know — this is not covered in the operational policy documents. "
            "I am escalating this ticket to a human specialist."
        )
        append_message(session_id, "agent", reply)
        return {
            "reply": reply,
            "citations": [],
            "escalated": True,
            "conflict_detected": False,
            "pending_approval": None,
            "active_order_id": get_active_order(session_id),
            "trace": trace,
        }

    conflict = detect_conflict(chunks)
    citations = format_citations_list(chunks)
    prefix = "⚠️ Policy conflict detected (dated addendum vs. base policy):\n\n" if conflict else ""
    reply = prefix + "\n\n".join(c["content"] for c in chunks[:2])
    append_message(session_id, "agent", reply)
    return {
        "reply": reply,
        "citations": citations,
        "escalated": False,
        "conflict_detected": conflict,
        "pending_approval": None,
        "active_order_id": get_active_order(session_id),
        "trace": trace,
    }