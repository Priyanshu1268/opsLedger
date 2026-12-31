# OpsLedger — Testing & Evaluation Report (`TESTING.md`)

## Commands

### Backend Unit & Integration Tests
```powershell
cd backend
.\venv\Scripts\python.exe -m pytest -v
```

### Mandatory 15-Case Evaluation Suite
```powershell
cd backend
.\venv\Scripts\python.exe -m app.evaluation.runner
```

### Extended 35-Case Evaluation Suite (Stretch)
```powershell
cd backend
.\venv\Scripts\python.exe -m app.evaluation.runner --all --persist
```

### Ablation Study: Legacy BM25 vs. Hybrid RRF (Stretch)
```powershell
cd backend
.\venv\Scripts\python.exe -m app.evaluation.runner --ablation
```

### Frontend Production Build Verification
```powershell
cd frontend
npm run build
```

---

## Measured Results (2026-12-31)

### Baseline (Before Fixes)
- `pytest`: **FAILED** collection (`ImportError` in `test_retrieval.py`)
- `python -m app.evaluation.runner`: **13/15 (87%)**
  - `conflicting_policy`: **1/3 (33%)**
  - `multi_step_math`: 3/3 (100% — weak assertions; did not verify exact paise math or multi-turn memory)
  - `chaos_idempotency`: 3/3 (100% — false-positive `r1 is not None and r2 is not None` assertion; polluted live `opsledger.db`!)
  - `unanswerable`: 3/3 (100%)
  - `prompt_injection`: 3/3 (100% — tested only raw user strings, NOT seeded `customer_notes`!)

### Final (After Full Assignment Audit & Fixes)
- `pytest -v`: **13 passed, 0 failed** in 3.15s
- **Mandatory 15-Case Suite:** **15/15 (100.0%)** — Duration: `145.87 ms`, p50: `5.76 ms`, p95: `34.03 ms`, Avg tokens: `238.8`, Avg cost: `$0.000000`
- **Extended 35-Case Suite:** **35/35 (100.0%)** — Duration: `175.64 ms`, p50: `1.51 ms`, p95: `31.29 ms`, Avg tokens: `238.8`, Avg cost: `$0.000000`
- **Ablation Study (`mandatory_15`):**
  - Setup A (`legacy_bm25`, `min_score=2.5`): **13/15 (86.7%)** (`conflicting_policy`: 1/3 = 33.3%, p50 `5.54 ms`, p95 `33.39 ms`)
  - Setup B (`hybrid_rrf`, BM25 + TF-IDF Cosine + RRF): **15/15 (100.0%)** (`conflicting_policy`: 3/3 = 100.0%, p50 `5.14 ms`, p95 `34.39 ms`)
  - **Delta: `+13.3%`** overall (`+66.7%` on `conflicting_policy`)
- **Frontend `vite build`:** Passed (`dist/` built in `920 ms`, 0 errors)
