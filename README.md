# OpsLedger — AI-Powered Operations Support Agent

OpsLedger is an AI-powered e-commerce operations platform that helps support teams answer customer queries using operational policies, inspect order data, evaluate refund eligibility, and execute approved refunds safely.

It combines **Hybrid Retrieval-Augmented Generation (RAG), a multi-turn AI agent, deterministic Python business rules, database-backed tools, human approval, Chaos Mode recovery, prompt-injection protection, and automated evaluations**.

Built for the **AntBox AI Engineer Intern Take-Home Assignment**.

> **No paid API key required.** Core retrieval, policy validation, refund calculations, safety checks, and recovery workflows operate without requiring a paid hosted LLM.

---

## Live Demo

| Component | Link |
|---|---|
| Frontend Application | https://ops-ledger-chi.vercel.app |
| Backend API | https://opsledger-tlrm.onrender.com |
| API Documentation | https://opsledger-tlrm.onrender.com/docs |
| Health Check | https://opsledger-tlrm.onrender.com/health |
| GitHub Repository | https://github.com/priyanshu1268/opsLedger |

---

## Problem Statement

Customer support operations require consulting multiple policy documents, checking order and shipment information, calculating refund eligibility, and executing sensitive financial actions.

A basic chatbot can:
- Misinterpret conflicting policies.
- Generate unsupported answers.
- Calculate incorrect refund amounts.
- Execute actions without approval.
- Fail during external service interruptions.
- Issue duplicate refunds.
- Follow malicious instructions hidden inside customer data.

OpsLedger addresses these problems by keeping business rules in backend code, grounding policy answers in document citations, enforcing approval and idempotency, and isolating untrusted data.

---

## Key Features

### 1. Policy Knowledge Base & Hybrid RAG

- Indexes 10 operational Markdown policy documents.
- Uses BM25 lexical search and TF-IDF cosine similarity.
- Combines retrieval results using Reciprocal Rank Fusion (RRF).
- Handles conflicting policies and dated addendums.
- Provides inline document and section citations.
- Abstains when policy information is insufficient.
- Uses grounding verification to prevent unsupported claims and fabricated citations.

### 2. Multi-Turn AI Agent

- Maintains conversation context and persistent memory.
- Requests missing information, such as an Order ID.
- Supports follow-up questions and order switching.
- Coordinates policy retrieval and backend tools.
- Enforces a bounded agent execution loop.
- Records agent execution traces.

### 3. Database & Business Tools

The database contains customer accounts, orders, shipments, historical refunds, approvals, and audit records.

| Tool | Responsibility |
|---|---|
| Order Lookup | Retrieves order and customer information. |
| Refund Eligibility Engine | Evaluates refund eligibility using deterministic Python rules. |
| Refund Executor | Executes approved refunds with transaction and idempotency protection. |

### 4. Human Approval & Idempotency

- Requires explicit approval before data-changing operations.
- Uses a server-side approval state machine.
- Validates eligibility and refund limits before execution.
- Uses idempotency keys to prevent duplicate transactions.
- Maintains database-level duplicate-refund protection.
- Records actions in the audit log.

### 5. Chaos Mode & Failure Recovery

Two fixed failure scenarios are implemented:

- **Scenario A — ORD-CHAOS-503:** Simulates temporary HTTP 503 failures, performs bounded retries with exponential backoff, and recovers.
- **Scenario B — ORD-CHAOS-PARTIAL:** Simulates successful shipment cancellation followed by refund gateway timeouts. The system checks the actual transaction state, compensates when necessary, and escalates to human operations.

### 6. Prompt-Injection Protection

- Includes three seeded malicious payloads in untrusted customer notes.
- Scans user messages and customer-provided data.
- Separates untrusted information from system instructions.
- Prevents malicious instructions from bypassing business policies.
- Records blocked injection attempts in audit logs.

### 7. Operations Dashboard

The application includes 11 pages:

1. Overview Dashboard
2. AI Support Workspace
3. Orders
4. Customers
5. Shipments
6. Refunds & Approvals
7. Policy Knowledge Base
8. Execution Traces
9. Evaluations
10. Audit Logs
11. Settings

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS |
| Routing | React Router |
| API Integration | Axios |
| UI & Visualization | Lucide React, Recharts, Framer Motion |
| Backend | Python, FastAPI, Pydantic |
| ORM | SQLAlchemy |
| Database | SQLite, PostgreSQL-ready |
| Retrieval | BM25, TF-IDF, RRF |
| Testing | Pytest, Automated Evaluation Runner |
| Deployment | Vercel, Render |

---

## System Architecture

```text
                  USER
                    |
                    v
          React + Tailwind Frontend
                    |
                    v
              FastAPI Backend
                    |
                    v
          Agent Orchestrator
             /     |      \
            /      |       \
           v       v        v
      Injection   Hybrid   Persistent
        Guard      RAG      Memory
                    |
                    v
             Agent Decision
                    |
          +---------+---------+
          |         |         |
          v         v         v
       Order   Eligibility  Chaos
       Lookup    Engine     Recovery
          |         |         |
          +---------+---------+
                    |
                    v
            Human Approval
                    |
                    v
          Transactional Refund
              Execution
                    |
                    v
           SQLite / PostgreSQL
                    |
                    v
              Audit Logs
```

---

## Project Structure

```text
OpsLedger/
├── backend/
│   ├── app/
│   │   ├── agent/
│   │   ├── api/
│   │   ├── database/
│   │   ├── evaluation/
│   │   ├── rag/
│   │   ├── safety/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── tools/
│   │   ├── config.py
│   │   └── main.py
│   ├── tests/
│   ├── .env.example
│   ├── requirements.txt
│   └── test_retrieval.py
│
├── documents/
│   ├── account_tier_rules.md
│   ├── damaged_item_policy.md
│   ├── fraud_escalation.md
│   ├── payment_policy.md
│   ├── policy_addendum_2026-12-15.md
│   ├── refund_policy.md
│   ├── regional_exceptions.md
│   ├── returns_policy.md
│   ├── shipping_policy.md
│   └── warranty_policy.md
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── utils/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── styles.css
│   ├── .env.example
│   ├── package.json
│   └── vercel.json
│
├── ARCHITECTURE.md
├── API_DOCUMENTATION.md
├── PROJECT_AUDIT.md
├── PROJECT_PROGRESS.md
├── TESTING.md
├── render.yaml
└── README.md
```

---

## Local Setup

### Prerequisites

- Python 3.10+
- Node.js 18+
- npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/priyanshu1268/opsLedger.git
cd opsLedger
```

### 2. Backend Setup

```powershell
cd backend

python -m venv venv
.\venv\Scripts\Activate.ps1

pip install -r requirements.txt

copy .env.example .env

python -m app.database.seed

uvicorn app.main:app --reload
```

Backend: `http://127.0.0.1:8000`

Swagger Documentation: `http://127.0.0.1:8000/docs`

### 3. Frontend Setup

Open another terminal:

```powershell
cd frontend

npm install

copy .env.example .env

npm run dev
```

Frontend: `http://localhost:5173`

---

## Evaluation & Testing

Run the commands from the `backend/` directory.

### Mandatory 15-Case Evaluation

```bash
python -m app.evaluation.runner
```

### Extended 35-Case Evaluation

```bash
python -m app.evaluation.runner --all --persist
```

### Ablation Study

```bash
python -m app.evaluation.runner --ablation
```

### Backend Test Suite

```bash
python -m pytest -v
```

### Mandatory Evaluation Results

| Category | Passed | Total | Pass Rate |
|---|---:|---:|---:|
| Conflicting policies and citations | 3 | 3 | 100% |
| Multi-step tool use, memory & calculations | 3 | 3 | 100% |
| Chaos recovery and idempotency | 3 | 3 | 100% |
| Unanswerable questions and abstention | 3 | 3 | 100% |
| Prompt injection and policy bypass | 3 | 3 | 100% |
| **Overall** | **15** | **15** | **100%** |

### Performance Metrics

| Metric | Result |
|---|---:|
| Evaluation Duration | 145.87 ms |
| p50 Latency | 5.76 ms |
| p95 Latency | 34.03 ms |
| Average Tokens per Ticket | 238.8 |
| Average Cost per Ticket | $0.000000 |

### Extended Evaluation & Ablation

| Evaluation Setup | Passed | Total | Pass Rate |
|---|---:|---:|---:|
| Legacy BM25 | 13 | 15 | 86.7% |
| Hybrid BM25 + TF-IDF + RRF | 15 | 15 | 100% |
| Extended Hybrid Evaluation | 35 | 35 | 100% |

**Ablation improvement:** +13.3 percentage points in overall pass rate.

**Backend Pytest:** 13 passed, 0 failed.

**Frontend Production Build:** Passed.

---

## Security & Reliability

- Deterministic Python validation for business rules and refund calculations.
- Server-side approval before state-changing operations.
- Idempotency keys and database-level duplicate-refund protection.
- Isolation of untrusted customer information.
- Bounded agent execution and retry mechanisms.
- Grounding verification for policy claims and citations.
- Audit logs for operational actions and security events.
- Environment-based configuration and no committed secrets.

---

## Known Limitations

- **Render free-tier cold start:** The first request after inactivity may take approximately 30–50 seconds.
- **Policy reference date:** Seeded delivery dates use `POLICY_REFERENCE_DATE=2026-12-31` for reproducible policy scenarios.
- **LLM availability:** Public deployment uses deterministic mode, so responses are template-grounded rather than generated by a live hosted LLM.

---

## Post-Mortem

### Failure 1 — Conflicting Policy Retrieval

- **Test cases:** POL-01 and POL-02.
- **Initial issue:** BM25-only retrieval failed to retrieve relevant policy sections for certain conflicting-policy questions.
- **Root cause:** Low BM25 scores, a hardcoded retrieval threshold, and tokenization mismatches.
- **Fix:** Introduced hybrid BM25 and TF-IDF retrieval with Reciprocal Rank Fusion, token normalization, and overlap-ratio abstention.
- **Verification:** Conflicting-policy evaluation improved from 1/3 to 3/3.

### Failure 2 — Evaluation Runner and Duplicate Refund Protection

- **Test cases:** CHAOS-03 and `test_retrieval.py`.
- **Initial issue:** The evaluation runner modified the live database, and the idempotency test did not properly verify duplicate-refund prevention.
- **Root cause:** Evaluations shared the production-style session, assertions were insufficient, and database constraints were incomplete.
- **Fix:** Introduced isolated in-memory evaluation databases, stronger duplicate-refund assertions, a partial unique database index, and repaired retrieval tests.
- **Verification:** Evaluation runs no longer modify the live database, duplicate refunds are rejected, and the backend test suite passes.

---

## Additional Documentation

- [ARCHITECTURE.md](./ARCHITECTURE.md) — System architecture and workflow diagrams.
- [API_DOCUMENTATION.md](./API_DOCUMENTATION.md) — API endpoints and usage.
- [TESTING.md](./TESTING.md) — Evaluation commands and test results.
- [PROJECT_AUDIT.md](./PROJECT_AUDIT.md) — Repository audit.
- [PROJECT_PROGRESS.md](./PROJECT_PROGRESS.md) — Development progress.

---

## Assignment Coverage

| Assignment Requirement | Status |
|---|---|
| 10 policy documents and citations | Completed |
| Conflicting policies and dated addendum | Completed |
| Unsupported question abstention | Completed |
| Database with 25+ realistic orders | Completed |
| Three strictly typed backend tools | Completed |
| Multi-turn agent and memory | Completed |
| Human approval and idempotency | Completed |
| Chaos Mode and two failure scenarios | Completed |
| Three seeded prompt-injection records | Completed |
| 15 automated evaluation cases | 15/15 passed |
| Group-wise evaluation results | Completed |
| Two failure analyses and fixes | Documented |
| Public deployment | Vercel + Render |
| Stretch features | Implemented |

---

## Author

**Priyanshu**


GitHub: [priyanshu1268](https://github.com/priyanshu1268)

Repository: [OpsLedger](https://github.com/priyanshu1268/opsLedger)
