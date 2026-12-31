# OpsLedger — API Documentation (`API_DOCUMENTATION.md`)

Interactive Swagger UI is automatically served by FastAPI at `http://127.0.0.1:8000/docs`.

## Health & Dashboard
- `GET /health` — Backend & database health check.
- `GET /api/dashboard/stats` — Aggregated KPIs, 6 chart series, recent orders/refunds, pending approvals, audit events, system health.
- `GET /api/search?q=<term>` — Global search across orders, customers, refunds, and policy documents.

## Operations (Read & Update)
- `GET /api/orders?search=&status=&category=&sort_by=&sort_dir=&page=&page_size=` — Paginated, sortable, filterable orders list.
- `GET /api/orders/{order_id}` — Full order detail including customer, shipment, masked payment info, refund history, and live deterministic eligibility evaluation.
- `GET /api/customers?search=&tier=&region=&flagged_only=` — Customers directory with order/refund counts and lifetime spend.
- `GET /api/customers/{customer_id}` — Full customer detail with orders and refunds.
- `PATCH /api/customers/{customer_id}/notes` — Update untrusted `customer_notes` (logged to audit trail).
- `GET /api/shipments?search=&status=&carrier=` — Shipment tracking table and carrier filters.
- `GET /api/refunds?search=&status=` — Refund ledger filtered by `pending | approved | processing | completed | failed | escalated`.

## AI Agent, Conversations & Approvals
- `GET /api/conversations?search=&saved_only=` — Persistent conversation list.
- `POST /api/conversations` — Create a new conversation session.
- `GET /api/conversations/{session_id}` — Conversation messages + active order context.
- `PATCH /api/conversations/{session_id}` — Update title or saved flag.
- `DELETE /api/conversations/{session_id}/messages` — Clear conversation history & active order memory.
- `POST /api/agent/chat` — Send multi-turn message (`session_id`, `message`, optional `chaos_mode`). Returns `reply`, `citations`, `escalated`, `conflict_detected`, `pending_approval`, `order_context`, `eligibility`, `chaos_result`, `trace_id`, `trace`, `grounding`, `duration_ms`.
- `GET /api/approvals?status=` — Approval queue (`PENDING | APPROVED | REJECTED | EXECUTED | FAILED`).
- `POST /api/approvals/{approval_id}/decide` — Server-side decision (`APPROVE | REJECT`) triggering atomic refund execution or rejection.

## Knowledge Base, Traces, Chaos & Evaluations
- `GET /api/policies?search=&category=` — All 10 indexed policy documents with metadata, conflicts, effective dates, and sections.
- `GET /api/policies/{filename}` — Full policy document detail.
- `GET /api/rag/search?q=<query>&top_k=4&mode=hybrid|bm25|vector` — Policy retrieval with BM25, TF-IDF cosine, RRF scores, conflict flag, and abstention.
- `GET /api/traces?status=&search=&limit=` — Agent execution trace history (tool calls, scores, retries, duration, grounding).
- `GET /api/chaos/status` — Chaos Mode status & scenario metadata.
- `POST /api/chaos/run` — Execute real Chaos Mode Scenario A (`"503"`) or Scenario B (`"partial"`).
- `GET /api/evaluations` — Persisted evaluation runs & history.
- `POST /api/evaluations/run` — Execute `mandatory_15` or `extended_35` against an isolated in-memory DB and persist metrics.
- `GET /api/audit-logs?event_type=&severity=&search=&limit=` — Filterable immutable audit log.
- `GET /api/settings` / `PATCH /api/settings` — Read/update non-secret app settings and inspect backend/DB/LLM health.

## Backwards-Compatible Tool Endpoints
- `GET /tools/order-lookup/{order_id}`
- `POST /tools/eligibility`
- `POST /tools/refund-execute` (server-side approval, idempotency key, DB partial unique index, and policy amount ceiling enforced)
