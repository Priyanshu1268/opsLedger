# OpsLedger — AI-Powered E-Commerce Support & Refund Operations Platform

OpsLedger is a production-style AI operations platform built for the AntBox AI Engineer Intern Take-Home Assignment. It combines a **bounded multi-turn AI agent**, **hybrid BM25 + TF-IDF cosine RAG with Reciprocal Rank Fusion**, a **deterministic Python refund eligibility engine**, **server-side human approval workflows**, **database-level idempotency**, **real Chaos Mode fault recovery**, **prompt-injection defense**, and an **enterprise 11-page React + Tailwind SaaS dashboard**.

> **Zero paid API key required.** Core retrieval, policy precedence, refund calculations, safety guards, and Chaos Mode run deterministically out of the box. Local Ollama models are optionally supported via `LLM_PROVIDER=ollama`.

---

## Core Problems Solved
1. **Hallucination-free refund math:** Eligibility rules, return windows, tier overrides, regional exceptions, and integer paise calculations run strictly in Python (`app/tools/eligibility.py`), never inside an LLM.
2. **Conflicting policy resolution:** Handles real conflicts (`RP-01` vs `RP-02`/`DI-01`/`AT-01`) and the dated addendum (`policy_addendum_2026-12-15.md` / `ADD-01` superseding `RP-01` & `RT-01` for Electronics delivered on or after `2026-12-15`).
3. **Financial safety:** Mandatory server-side human approval (`PENDING → APPROVED/REJECTED → EXECUTED/FAILED`), unique idempotency keys, and a **database-level partial unique index** (`uq_active_refund_per_order`) prevent duplicate refunds even under concurrent requests or frontend bypasses.
4. **Resilience under partial failures:** Real Chaos Mode backend fixtures test exponential-backoff retries (`ORD-CHAOS-503`) and shipment-cancel compensation after refund gateway timeout (`ORD-CHAOS-PARTIAL`).
5. **Indirect prompt-injection defense:** Three seeded malicious payloads inside untrusted `customer_notes` are scanned, isolated, ignored, and audited.

---

## Tech Stack
- **Frontend:** React 19, Vite, Tailwind CSS v4, React Router, Axios, Lucide React, Recharts, React Hook Form, Zod, Framer Motion
- **Backend:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.x
- **Database:** SQLite (WAL mode for local dev), PostgreSQL-ready for production (`render.yaml`)
- **RAG & Safety:** `rank-bm25`, `numpy` TF-IDF cosine vectors, Reciprocal Rank Fusion (RRF), regex + isolation prompt-injection guard, grounding verifier

---

## All 11 Application Pages
1. **Overview Dashboard** — 8 live KPI cards, 6 Recharts visualizations, pending approvals, system health, recent activity
2. **AI Support Workspace** — 3-panel workspace (conversation history & presets, multi-turn markdown chat with citations & approval modal, live context & tool trace inspector)
3. **Orders Management** — Search, filters, sorting, pagination, detailed order drawer with eligibility breakdown
4. **Customers** — Tier/region/fraud filters, order/refund history, editable untrusted customer notes
5. **Shipments** — Tracking IDs, carriers, delayed/cancelled status filters, detail drawer
6. **Refunds & Approvals** — Filterable refund ledger + interactive server-side Approval Queue
7. **Policy Knowledge Base** — All 10 operational policies, conflict/addendum/superseded highlights, interactive hybrid/BM25/vector search tester
8. **Execution Traces** — Structured timeline of tool calls, retrieval scores, retries, grounding scores, and latency
9. **Evaluations** — Run `mandatory_15` or `extended_35` directly from UI with group-wise bar chart and p50/p95 latency
10. **Audit Logs** — Filterable immutable security, approval, refund, idempotency, and Chaos Mode events
11. **Settings** — Zod-validated config, AI/DB health status, Chaos Mode toggle & live Scenario A/B runners

---

## Quick Start (Local Development)

### 1. Backend (Windows PowerShell)
```powershell
cd backend
.\venv\Scripts\Activate.ps1
# First time: pip install -r requirements.txt
copy .env.example .env
python -m app.database.seed
uvicorn app.main:app --reload
```
- API Docs (Swagger): http://127.0.0.1:8000/docs
- Health Check: http://127.0.0.1:8000/health

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```
- Open: http://localhost:5173

---

## Running Evaluations & Tests
```powershell
cd backend
# Run mandatory 15-case evaluation suite (isolated in-memory DB)
python -m app.evaluation.runner

# Run extended 35-case evaluation suite and persist to dashboard history
python -m app.evaluation.runner --all --persist

# Run pytest backend suite
python -m pytest -v
```

### Actual Evaluation Results
| Suite | conflicting_policy | multi_step_tools | chaos_idempotency | unanswerable | prompt_injection | Total | Duration | p50 | p95 | Avg Tokens | Avg Cost |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Baseline (starter / `legacy_bm25`) | 1/3 (33.3%) | 3/3* | 3/3* | 3/3 (100.0%) | 3/3* | **13/15 (86.7%)** | — | 5.54 ms | 33.39 ms | — | $0.000000 |
| Final (`mandatory_15` / `hybrid_rrf`) | **3/3 (100.0%)** | **3/3 (100.0%)** | **3/3 (100.0%)** | **3/3 (100.0%)** | **3/3 (100.0%)** | **15/15 (100.0%)** | 145.9 ms | 5.76 ms | 34.03 ms | 238.8 | $0.000000 |
| Final (`extended_35` / `hybrid_rrf`) | **7/7 (100.0%)** | **13/13 (100.0%)** | **5/5 (100.0%)** | **5/5 (100.0%)** | **5/5 (100.0%)** | **35/35 (100.0%)** | 175.6 ms | 1.51 ms | 31.29 ms | 238.8 | $0.000000 |

*\*Starter baseline had weak assertions (missing DB `customer_notes` check, missing exact math check, false-positive `r1 is not None` idempotency check that polluted live `opsledger.db`).*

### Ablation Study (`python -m app.evaluation.runner --ablation`)
| Setup | Passed | Pass Rate | `conflicting_policy` | p50 Latency | p95 Latency |
|---|---|---|---|---|---|
| Setup A: Legacy BM25 (`min_score=2.5`, raw tokens) | 13/15 | **86.7%** | 1/3 (33.3%) | 5.54 ms | 33.39 ms |
| Setup B: Hybrid BM25 + TF-IDF Vector (RRF) | 15/15 | **100.0%** | 3/3 (100.0%) | 5.14 ms | 34.39 ms |
| **Delta** | **+2** | **+13.3%** | **+66.7%** | -0.40 ms | +1.00 ms |

*(Note: Remember to review and rewrite the Post-Mortem section below in your own words before submitting, as required by the assignment brief.)*

---

## Post-Mortem: Real Failures Caught & Exact Fixes

### Failure 1 — Conflicting Policy Retrieval Missed Valid Hits (1/3 = 33%)
- **Symptom:** Running the baseline `python -m app.evaluation.runner` failed `conflicting_policy` at **1/3**.
- **Root Cause:** On the small 12-chunk corpus, BM25 IDF values compressed below the hardcoded `min_score=2.5` threshold (`refund_policy.md` scored `2.4904` for `"restocking fee after 14 days defective"`, and both `account_tier_rules.md` at `2.1905` and `refund_policy.md` at `2.2086` were dropped for `"enterprise tier restocking fee waiver"`). Additionally, `"waiver"` did not match `"waived"`.
- **Fix:** Replaced BM25-only retrieval with a **Hybrid Retriever** combining BM25 + TF-IDF cosine vector similarity via **Reciprocal Rank Fusion (RRF)** in `app/rag/retrieval.py`, added lightweight normalization/synonym mapping, and calibrated abstention using token-overlap ratios. Re-running evaluations also caught `"Can I pay using Dogecoin on Mars?"` falsely matching `"pay"` -> `"payment_policy.md"`, which was fixed by requiring `overlap_ratio >= 0.45` for multi-word queries.
- **Result:** `conflicting_policy` jumped from **1/3 (33%) → 7/7 (100%)**, while `unanswerable` stayed **5/5 (100%)**.

### Failure 2 — Evaluation Runner Polluted Live DB & Masked Duplicate Refunds
- **Symptom:** Inspecting `opsledger.db` revealed `refunds` grew from **3 → 4** (`EVAL-IDEM-KEY-01`) after running the baseline evaluator. Meanwhile `test_retrieval.py` crashed `pytest` collection with `ImportError`.
- **Root Cause:** `runner.py` connected directly to the production `SessionLocal()` and asserted `r1 is not None and r2 is not None` (which passes even if two refunds are mistakenly created). Also, `models.py` lacked a DB-level partial unique constraint on active/completed refunds per order.
- **Fix:** Added an isolated in-memory SQLite fixture DB (`_make_isolated_db()`) to `runner.py`, enforced real replay/block assertions, added SQLAlchemy partial unique index `uq_active_refund_per_order` in `models.py` (compatible with both SQLite and PostgreSQL), and repaired `test_retrieval.py` imports.
- **Result:** Zero DB pollution, real duplicate-refund blocking verified at both application and DB level, and `pytest` passes **9/9**.

---

## Documentation
- [PROJECT_AUDIT.md](./PROJECT_AUDIT.md) — Complete initial repository audit
- [ARCHITECTURE.md](./ARCHITECTURE.md) — Mermaid system & safety flow diagrams
- [API_DOCUMENTATION.md](./API_DOCUMENTATION.md) — REST API endpoint reference
- [TESTING.md](./TESTING.md) — Test commands and verified metrics
- [PROJECT_PROGRESS.md](./PROJECT_PROGRESS.md) — Phase-by-phase completion log

---

## Deployment
- **Backend + PostgreSQL (Render):** Ready via [`render.yaml`](./render.yaml) and [`backend/Procfile`](./backend/Procfile). Set `CORS_ORIGINS` to your Vercel URL.
- **Frontend (Vercel):** Ready via [`frontend/vercel.json`](./frontend/vercel.json). Set `VITE_API_URL` to your Render backend URL.
- **Known limitation:** Public cloud deployment has not been executed from this local machine because Render/Vercel account credentials are not configured here. Local production build and full HTTP/DB verification passed cleanly.
