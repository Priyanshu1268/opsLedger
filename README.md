# OpsLedger

Agentic AI customer-support and refund operations system.

## Project layout
- `backend/`: FastAPI backend, agent orchestration, RAG, tools, database, safety, evaluation.
- `frontend/`: React + Vite frontend scaffold.
- `documents/`: Operational policy documents used by RAG.

## Backend setup (Windows PowerShell)
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs

## Frontend setup
```powershell
cd frontend
npm install
npm run dev
```

This is a starter scaffold, not a completed assignment. Implement and test the policy rules, approval flow, idempotency, Chaos Mode, and evaluation cases before submission.
