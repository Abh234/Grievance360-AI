# Grievance360 AI — Backend (FastAPI + LangGraph + FAISS + Gemini + Langfuse)

Modular Python 3.11+ backend powering the **Grievance360 AI** multilingual public grievance redressal platform.

## Architecture Overview

- **Framework:** FastAPI (`app/main.py`) with versioned REST APIs under `/api/v1` (`app/api/v1/router.py`).
- **Database & ORM:** SQLAlchemy 2.0 + Alembic (`app/models/`, PostgreSQL in production or SQLite for local/testing).
- **8-Agent LangGraph Orchestration (`app/orchestration/graph.py`):**
  1. **Intake Agent (`app/agents/intake_agent.py`):** Multilingual text intake (Marathi, Hindi, English), language detection, missing-information detection, clarification questions, and structured draft generation.
  2. **Classification Agent (`app/agents/classification_agent.py`):** Grounded strictly in `grievance_category_master.csv` (`C001`–`C030`) and `department_directory.csv`.
  3. **RAG Agent (`app/agents/rag_agent.py` & `app/rag/vector_store.py`):** Dense vector search using **FAISS** over the 800 historical cases in `mock_grievance_history.csv`. Supporting evidence only; never overrides policy.
  4. **Duplicate Agent (`app/agents/duplicate_agent.py`):** Multi-factor similarity (`0.60*Semantic + 0.25*Geographic + 0.15*Temporal`) to flag candidate `IncidentGroup` clusters while preserving every individual citizen `reference_number`.
  5. **Policy Agent (`app/agents/policy_agent.py`):** Deterministic gatekeeper enforcing `is_sensitive`, `hide_identity`, and confidence threshold (`>= 0.75`). Sensitive cases are **never** auto-closed and always held in `AWAITING_REVIEW`.
  6. **Predictive Agent (`app/agents/predictive_agent.py`):** Evaluates SLA breach risk against department SLAs and historical resolution durations, issuing pre-emptive escalation recommendations.
  7. **Action Agent (`app/agents/action_agent.py`):** Executes permission-checked, idempotent backend mutations (officer assignment, incident linking, escalations, simulated notifications/webhooks, `AiDecision`, and `AuditLog` with `actor="AI_SYSTEM"`).
  8. **Supervisor Agent (`app/agents/supervisor_agent.py`):** Validates workflow outputs, policy gates, and step limits via LangGraph `MemorySaver` checkpointing.
- **LLM & Observability:**
  - **Gemini API (`app/llm/gemini_client.py`):** Structured Pydantic output parsing with prompt-injection sanitization and deterministic fallback when `GEMINI_API_KEY` is unset.
  - **Langfuse (`app/observability/langfuse_client.py`):** Redacted span tracing per agent persisted to `agent_traces` and optionally exported to Langfuse when keys are configured.

## Local Setup & Execution

```powershell
# 1. Activate virtual environment (from repo root)
.\.venv\Scripts\Activate.ps1

# 2. Install backend dependencies
pip install -r backend/requirements.txt

# 3. Configure environment variables (copy .env.example to .env at repo root or backend/)
# Set GEMINI_API_KEY, DATABASE_URL, JWT_SECRET_KEY, LANGFUSE_* (optional)

# 4. Run the FastAPI server (from backend/)
cd backend
uvicorn app.main:app --reload --port 8000
```

- Swagger UI: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/api/v1/health`

## Datasets (`data/raw/`)

The backend automatically inspects and seeds from:
- `department_directory.csv` (20 departments)
- `grievance_category_master.csv` (30 categories with SLA & sensitivity flags)
- `mock_grievance_history.csv` (800 historical cases indexed into FAISS)

## Running Tests

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest tests -v
```
