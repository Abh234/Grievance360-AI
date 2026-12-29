# Step 1.4 — System Architecture & 8-Agent Workflow

## Architecture Layers
1. **Frontend:** React + Vite + Tailwind CSS + shadcn/ui + React Router + Axios + React Hook Form + Zod + Recharts + i18next.
2. **Backend API:** Python FastAPI (`/api/v1`) + Pydantic + JWT + RBAC + server-side policy enforcement.
3. **Database:** PostgreSQL (SQLAlchemy + Alembic, UUID primary keys). SQLite supported for zero-setup local dev/testing.
4. **AI Orchestration:** 8 specialized agents coordinated via explicit typed state and conditional routing (LangGraph).
5. **RAG Pipeline:** Sentence Transformers + FAISS (with local TF-IDF cosine fallback when offline).
6. **Observability & Audit:** Langfuse-compatible PII-redacted traces + append-only `audit_logs`.

## Eight Specialized AI Agents
| # | Agent | Responsibility | Output |
| --- | --- | --- | --- |
| 1 | **Intake Agent** | Multilingual text/voice processing, language detection, missing info prompts | Structured editable draft |
| 2 | **Classification Agent** | Master category, subcategory, department, urgency & confidence | Recommendation + explanation |
| 3 | **RAG Agent** | Retrieve top-k similar historical cases with source IDs | Supporting evidence bundle |
| 4 | **Duplicate Agent** | Compare semantic (`0.60S`), geographic (`0.25G`), temporal (`0.15T`) similarity | Candidate incident cluster (IDs preserved) |
| 5 | **Policy Agent** | Enforce sensitive flags, identity hiding & confidence threshold | `ALLOW` / `REVIEW` / `BLOCK` gate |
| 6 | **Predictive Agent** | Read configured SLA + backlog + risk factors | SLA risk band + escalation alert |
| 7 | **Action Agent** | Authorized, idempotent routing, work orders & mock notifications | Tool result + audit event |
| 8 | **Supervisor Agent** | Coordinate workflow, resolve conflicts, enforce human review gates | Final workflow status + traces |

## End-to-End Sequence
```text
Citizen Draft
  -> Citizen Explicit Confirmation
  -> Grievance Created (unique reference generated)
  -> Intake Normalization
  -> Classification
  -> RAG Retrieval (supporting evidence)
  -> Duplicate Analysis (D = 0.60S + 0.25G + 0.15T)
  -> Policy Gate
       |-- Sensitive / Identity-Hidden / Low Confidence --> AWAITING_REVIEW (Human Officer)
       +-- Eligible & Authorized ----------------------> Action Agent (Idempotent Assignment)
  -> Audit Log (actor=AI_SYSTEM) + Redacted Trace + Notifications
  -> Officer Investigation -> Resolution Proposed
  -> Citizen Confirmation -> RESOLVED (or Dispute -> Auto-REOPENED -> Escalation)
```
