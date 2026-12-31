# OpsLedger — Repository Audit (`PROJECT_AUDIT.md`)

**Audit Date:** 2026-12-31  
**Project Root:** `C:\Users\KIIT\Downloads\OpsLedger_Starter_Project\OpsLedger`  
**Status:** Starter scaffold audited before full implementation.

---

## 1. Repository Inventory

### Backend (`backend/`)
- `app/config.py` — Loads only `DATABASE_URL` (5 lines).
- `app/main.py` — Basic FastAPI app (184 lines) with `/health`, `/orders`, `/orders/{order_id}`, `/refunds`, `/tools/order-lookup/{order_id}`, `/tools/eligibility`, `/tools/refund-execute`, `/agent/chat`, `/rag/search`.
- `app/database/db.py` — SQLAlchemy engine/session setup (SQLite `check_same_thread=False`).
- `app/database/models.py` — 5 basic tables: `Customer`, `Account`, `Order`, `Shipment`, `Refund`.
- `app/database/seed.py` — Seeds 30 generic customers/accounts/orders/shipments + 3 historical refunds.
- `app/tools/order_lookup.py` — Looks up order/customer/account/shipment/refunds.
- `app/tools/eligibility.py` — Basic status & existing-refund check + integer bps fee calculation.
- `app/tools/refund_executor.py` — Idempotency key check, duplicate check, basic refund insert.
- `app/rag/ingestion.py` — Markdown heading splitter over `documents/*.md` (10 docs, 12 chunks).
- `app/rag/retrieval.py` — BM25-only retriever (`rank-bm25`).
- `app/rag/citations.py` — Formats `[doc — section]` pills and flags addendum-vs-other co-occurrence.
- `app/safety/injection_guard.py` — Regex-based prompt injection detector (11 patterns).
- `app/safety/recovery.py` — `run_with_retry` helper and `simulate_chaos_outcome` helper.
- `app/agent/memory.py` — In-memory Python dict `_SESSIONS` (lost on restart).
- `app/agent/orchestrator.py` — Rule-based message handler with hardcoded stubs.
- `app/agent/prompts.py` — 8-line system prompt constant (unused anywhere).
- `app/evaluation/runner.py` — Runs 15 hardcoded cases in Python.
- `app/evaluation/test_cases.json` — Stub with 5 `"todo"` items.
- `tests/test_health.py` — Single `/health` test.
- `test_retrieval.py` — Broken root-level script (crashes `pytest` collection).
- `opsledger.db` — Contains 30 customers, 30 accounts, 30 orders, 30 shipments, **4 refunds** (polluted by eval runner!).

### Documents (`documents/`) — All 10 Operational Policies Present
1. `account_tier_rules.md` (`AT-01`)
2. `damaged_item_policy.md` (`DI-01`)
3. `fraud_escalation.md` (`FR-01`)
4. `payment_policy.md` (`PM-01`)
5. `policy_addendum_2026-12-15.md` (`ADD-01` — partially replaces `RP-01`)
6. `refund_policy.md` (`RP-01`, `RP-02` — internal conflict on restocking fee waiver)
7. `regional_exceptions.md` (`RE-01` — EU 14-day cooling-off, IN COD refund rules)
8. `returns_policy.md` (`RT-01` — Digital/Perishable final sale)
9. `shipping_policy.md` (`SH-01`, `SH-02` — cancellation & timeout compensation)
10. `warranty_policy.md` (`WA-01` — 1-year limited electronics warranty)

### Frontend (`frontend/`)
- `package.json` — React, Vite, Axios, React Router (no Tailwind, Lucide, Recharts, Zod, Framer Motion).
- `src/App.jsx` — Single 272-line file with basic chat + 2-tab Orders/Refunds table.
- `src/services/api.js` — 4 basic `fetch` wrappers.
- `src/styles.css` — 203 lines of basic inline-style-era CSS.
- `src/components/`, `src/hooks/`, `src/pages/` — Empty `.gitkeep` folders.

---

## 2. Already Implemented Functionality
- FastAPI server boots and `/health` passes.
- All 10 policy markdown documents exist with real conflict (`RP-01` vs `RP-02`/`DI-01`/`AT-01`) and dated addendum (`ADD-01`, effective `2026-12-15`).
- `ingestion.py` parses all 10 markdown files into section chunks cleanly.
- `injection_guard.py` catches basic override phrases.
- `refund_executor.py` enforces unique `idempotency_key` at column level.

---

## 3. Partially Implemented Functionality
- **`tools/eligibility.py`**: Only checks `order.status` and existing refund. Completely ignores `delivered_at` / return window, `item_category`, `is_defective`, `is_opened`, `account.tier` (Standard/Plus/Enterprise), `region` (EU/IN), `fraud_flag`, and `ADD-01` addendum date precedence (`>= 2026-12-15`).
- **`agent/orchestrator.py`**: Hardcodes `POLICY_RULES`, hardcodes the citation `[refund_policy.md — RP-01: Standard refund window]` even when Enterprise/Damaged/Addendum applies, fakes Chaos Mode with static text instead of running real backend retries/recovery/compensation, never integrates optional LLM (Ollama), and never persists conversations or traces to the database.
- **`agent/memory.py`**: Volatile in-memory dict; lost on server restart.
- **`rag/retrieval.py`**: BM25-only with hardcoded `min_score=2.5` that drops valid policy hits on small corpora; no hybrid vector search, no RRF, no stemming, no effective-date/addendum precedence metadata.
- **`database/models.py`**: Missing `customer_notes`, `fraud_flag`, `item_category`, `is_defective`, `is_opened`, `shipping_fee_paise`, `payment_method`, `payment_status`, `delivered_at`, shipment carrier/dates, `PolicyDocument`, `Conversation`, `Message`, `ApprovalRequest`, `AgentExecutionTrace`, `AuditLog`, `EvaluationRun`, `AppSetting`.
- **`database/seed.py`**: Generic placeholder names (`Customer 1`..`Customer 30`); zero realistic scenarios for Electronics ADD-01, defective items, Digital/Perishable, fraud-flagged customers, 3 seeded `customer_notes` injection payloads, or the 2 Chaos Mode fixture orders.
- **API layer**: All endpoints crammed into `main.py`; missing endpoints for dashboard analytics, customers, shipments, policies, conversations, approvals workflow, traces, evaluations, audit logs, chaos config, and settings.
- **Frontend**: Only 1 basic chat + 2-tab table view. Missing all 11 enterprise SaaS pages, charts, dark mode, search/filters/pagination, approval modal, execution timeline, knowledge base viewer, and responsive shell.

---

## 4. Missing Functionality
- Persistent multi-turn conversations & saved chats.
- Server-side Human Approval state machine (`PENDING → APPROVED / REJECTED → EXECUTED / FAILED`).
- Real Chaos Mode backend execution path with bounded retries, exponential backoff, post-timeout state verification, and shipment compensation.
- Database-level partial unique index preventing duplicate active/completed refunds per order (not only per `idempotency_key`).
- Audit logging for all state-changing actions, approvals, idempotency conflicts, blocked injections, and fraud escalations.
- Persistent execution traces with retrieval scores, tool inputs/outputs, retries, duration, and grounding checks.
- Hybrid RAG (BM25 + TF-IDF cosine vector retrieval + Reciprocal Rank Fusion) with policy conflict resolution and claim grounding checks.
- Evaluation dashboard + persistent evaluation history with p50/p95 latency measurements.
- Optional Ollama LLM integration (gracefully falls back to deterministic grounded synthesis when no LLM is running/configured).
- Complete documentation (`ARCHITECTURE.md`, `API_DOCUMENTATION.md`, `TESTING.md`, production `README.md`) and deployment configs (`render.yaml`, `vercel.json`, `Procfile`, `.env.example`).

---

## 5. Broken Functionality (Verified by Execution)
1. **`pytest` crashes during collection**: `backend/test_retrieval.py` imports nonexistent `load_policy_documents` and `search_documents` from `app.rag.ingestion` and `app.rag.retrieval`, and calls `format_citation(doc, section)` with 2 arguments instead of a chunk dict.
2. **Evaluation baseline fails `conflicting_policy` (1/3 = 33%, Total 13/15 = 87%)**:
   - Query `"restocking fee after 14 days defective"`: `refund_policy.md` (`RP-01`) scored `2.4904` — dropped by `min_score=2.5` threshold (`damaged_item_policy.md` scored `1.1842`).
   - Query `"enterprise tier restocking fee waiver"`: BOTH `refund_policy.md` (`2.2086`) and `account_tier_rules.md` (`2.1905`) scored below `min_score=2.5`, and `"waiver"` didn't match `"waived"`.
3. **Evaluation runner pollutes production DB & has false-positive assertion**:
   - `runner.py` wrote `EVAL-IDEM-KEY-01` directly into `opsledger.db` (`refunds` grew from 3 → 4!).
   - Assertion `passed = (r1 is not None and r2 is not None)` would pass even if duplicate refunds were mistakenly created.
4. **`seed.py` contains a duplicate function stub** (`def seed_database(): raise NotImplementedError`) above the real definition.
5. **Policy configuration mismatch**: `main.py` sets `DEMO_POLICY_RULES["restocking_fee_bps"] = 0`, whereas `orchestrator.py` and `runner.py` set `1500`.
6. **`.with_for_update()` is a no-op in SQLite** and `refunds` table lacked a partial unique constraint on `(order_id)` for active/completed refunds.
7. **`orchestrator.py` references `order_data.get("customer_notes", "")`**, which `lookup_order()` never returned, and `Customer` didn't even have a `customer_notes` column — so DB-stored prompt-injection protection was completely dead code!
8. **`backend/.env.example` has literal `\n` characters on a single line** instead of actual newlines.

---

## 6. Architectural Problems
- Monolithic `main.py` mixes routes, schemas, hardcoded policy rules, and DB access.
- Monolithic `App.jsx` mixes UI, API logic, and state management.
- `DEMO_POLICY_RULES` bypasses the actual policy engine and disagrees across modules.
- No service/repository layer or strict Pydantic response schemas.
- `test_cases.json` is disconnected from `runner.py`.
- Evaluation runner hits the live DB instead of an isolated test/in-memory DB.
- No frontend validation, error boundaries, or dark mode design system.

---

## 7. Implementation Roadmap
1. **Phase 2:** Upgrade DB models, partial unique index, deterministic rich seed (32+ orders, 30 customers, 3 injection notes, 2 chaos fixtures, historical records), Pydantic schemas, clean `config.py`, fixed `.env.example`.
2. **Phase 3:** Upgrade RAG (hybrid BM25 + TF-IDF cosine + RRF + stemming + precedence metadata + grounding verifier), fix citations, upgrade `order_lookup.py` and deterministic `eligibility.py` covering all 10 docs & conflicts.
3. **Phase 4:** Upgrade `refund_executor.py` with server-side approval state machine (`PENDING → APPROVED / REJECTED → EXECUTED / FAILED`), audit logging, backend amount verification, and safe transaction handling.
4. **Phase 5:** Real Chaos Mode execution path (`ORD-CHAOS-503` retries/backoff, `ORD-CHAOS-PARTIAL` cancel → timeout → reconcile → compensate → escalate), enhanced `injection_guard.py`, persistent `memory.py`, multi-turn `orchestrator.py` with execution tracing & optional Ollama support.
5. **Phase 6:** Split backend into modular `app/api/` routers + services, wire all endpoints for all 11 pages + dashboard analytics + Swagger docs.
6. **Phase 7:** Rebuild frontend with React + Vite + Tailwind CSS v4 + React Router + Axios + Lucide + Recharts + Zod + React Hook Form + Framer Motion, featuring light/dark themes, collapsible sidebar, topbar, and all 11 fully functional pages.
7. **Phase 8:** Build data-driven 15-case mandatory evaluation suite (loaded from `test_cases.json`, isolated DB, real assertions, latency p50/p95, persisted runs) + expanded 35-case stretch suite + comprehensive `pytest` backend suite.
8. **Phase 9:** Run all tests, evals, frontend build, fix any errors, and perform end-to-end verification against live running backend.
9. **Phase 10:** Write `ARCHITECTURE.md`, `API_DOCUMENTATION.md`, `TESTING.md`, full `README.md` (with REAL post-mortem from our audit failures!), and deployment configs (`render.yaml`, `vercel.json`, `Procfile`).
