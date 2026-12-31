# OpsLedger — System Architecture (`ARCHITECTURE.md`)

## 1. High-Level Architecture

```mermaid
flowchart LR
    UI["React + Vite + Tailwind SaaS UI (11 Pages)"]
    API["FastAPI Modular Routers (/api/*)"]
    AGENT["Bounded Multi-Turn Agent Orchestrator"]
    GUARD["Prompt Injection Guard (User + DB customer_notes)"]
    RAG["Hybrid RAG (BM25 + TF-IDF Cosine + RRF)"]
    ELIG["Deterministic Eligibility Engine (Python, Integer Paise)"]
    APR["Approval State Machine (PENDING -> APPROVED/REJECTED -> EXECUTED/FAILED)"]
    EXEC["Transactional Refund Executor (Idempotency + Partial Unique Index)"]
    CHAOS["Chaos Mode Recovery Engine (503 Backoff + 504 Compensation)"]
    DB[("SQLite (local WAL) / PostgreSQL (prod)")]

    UI -->|Axios REST| API
    API --> AGENT
    AGENT --> GUARD
    AGENT --> RAG
    AGENT --> ELIG
    AGENT --> CHAOS
    AGENT -->|Creates PENDING| APR
    API -->|Human Decision| APR
    APR -->|Validated Server-Side| EXEC
    EXEC --> DB
    CHAOS --> DB
    API --> DB
```

## 2. Refund Safety & Approval Flow

```mermaid
sequenceDiagram
    participant U as Operations User
    participant FE as React Workspace
    participant BE as FastAPI Backend
    participant EE as Eligibility Engine
    participant DB as SQLite / PostgreSQL

    U->>FE: "Refund ORD008"
    FE->>BE: POST /api/agent/chat
    BE->>BE: injection_guard(user_message)
    BE->>DB: lookup_order("ORD008")
    BE->>BE: injection_guard(customer_notes)
    BE->>EE: check_refund_eligibility("ORD008")
    EE-->>BE: eligible=true, fee=1500bps, net=₹4,250.00
    BE->>DB: Insert ApprovalRequest (PENDING) + AgentExecutionTrace
    BE-->>FE: Proposal + citations + ApprovalModal payload
    U->>FE: Clicks "Approve & Execute"
    FE->>BE: POST /api/approvals/{id}/decide (APPROVE)
    BE->>DB: Transaction: idempotency check + partial unique index + refund insert + payment_status='refunded' + AuditLog
    BE-->>FE: Receipt (refund_id, transaction_ref, idempotency_key)
```

## 3. Core Architectural Invariants

1. **Zero LLM Financial Math:** The LLM never decides eligibility, dates, restocking fees, or monetary totals. Everything computes deterministically in `app/tools/eligibility.py` using integer paise arithmetic.
2. **Database-Level Duplicate Prevention:** `refunds` enforces BOTH a unique `idempotency_key` column AND a partial unique index `uq_active_refund_per_order` on `order_id WHERE status IN ('pending', 'approved', 'processing', 'completed')`.
3. **Untrusted Data Isolation:** `customer_notes` and user prompts are always scanned by `app/safety/injection_guard.py` and never allowed to alter policy rules, waive fees, or bypass human approval.
4. **No Paid API Key Required:** Core retrieval, eligibility, safety, chaos recovery, and grounded synthesis run deterministically with zero external key requirement. Ollama local LLM is supported optionally via `LLM_PROVIDER=ollama`.
5. **Isolated Evaluations:** `app/evaluation/runner.py` creates a fresh in-memory SQLite fixture DB per run so test executions never pollute `opsledger.db`.
