<div align="center">

# Grievance360 AI

### *From Complaint Submission to Intelligent Resolution.*

**An AI-powered multilingual public grievance redressal platform built with React, FastAPI, SQLAlchemy, LangGraph, Google Gemini, FAISS RAG, and Langfuse observability.**

[![Frontend CI](https://img.shields.io/badge/Frontend-React%2019%20%2B%20Vite%20%2B%20Tailwind-2563EB?style=for-the-badge)](frontend/)
[![Backend CI](https://img.shields.io/badge/Backend-FastAPI%20%2B%20SQLAlchemy%20%2B%20Alembic-12345A?style=for-the-badge)](backend/)
[![AI Orchestration](https://img.shields.io/badge/AI-LangGraph%208--Agent%20Pipeline-F59E0B?style=for-the-badge)](backend/app/orchestration/graph.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-15803D?style=for-the-badge)](LICENSE)

[**Live Web App (Vercel)**](https://grievance360-ai.vercel.app/) · [**Live API Docs (Render)**](https://grievance360-backend.onrender.com/docs) · [**API Health**](https://grievance360-backend.onrender.com/api/v1/health) · [**DB Health**](https://grievance360-backend.onrender.com/api/v1/health/db)

</div>

---

## 1. Project Overview

**Grievance360 AI** transforms traditional public complaint portals into an intelligent, proactive, multilingual, and auditable grievance redressal ecosystem inspired by Maharashtra's citizen-service experience.

Instead of static forms and manual triage, Grievance360 AI combines **three role-based web portals** (Citizen, Officer, Administrator) with an **8-agent LangGraph orchestration pipeline** that understands Marathi, Hindi, and English complaints, retrieves historical precedents via FAISS, clusters duplicate incidents without ever dropping individual citizen IDs, enforces mandatory human-review policy gates on sensitive cases, monitors SLA breach risks proactively, and logs every action to an immutable audit trail.

---

## 2. Problem Statement

Conventional public grievance portals suffer from:
- **Language & Accessibility Barriers:** Non-technical citizens struggle to select exact bureaucratic categories in English.
- **Manual Routing Bottlenecks:** Unstructured text complaints are misrouted or delayed across departments.
- **No Institutional Memory:** Officers resolve recurring issues without visibility into similar past resolutions.
- **Duplicate Overload:** Multiple citizens reporting the same local outage create fragmented tickets or risk silent merging.
- **Reactive SLA Tracking:** Delays are noticed only *after* deadlines breach.
- **Sensitive Case Risks:** Confidential complaints (e.g., harassment, safety, corruption) require strict identity protection and mandatory human review.

---

## 3. Our Solution

Grievance360 AI solves these challenges with:
- **Guided Multilingual Intake + AI Assistant:** Accepts text or voice in **English, मराठी (Marathi), and हिंदी (Hindi)**, preserves original text alongside an editable translation, and enforces an **explicit citizen confirmation gate** before creating any ticket.
- **Deterministic Policy Gatekeeper:** Grounded strictly in `data/raw/grievance_category_master.csv` (`C001`–`C030`). Sensitive/identity-protected or low-confidence cases (`< 0.75`) are held in `AWAITING_REVIEW` and can never be auto-closed.
- **RAG Case Memory:** Indexes 800 historical cases (`data/raw/mock_grievance_history.csv`) into a vector store (`FAISS` with NumPy fallback) as supporting evidence for drafts and officer review.
- **Multi-Factor Duplicate Clustering:** Groups related complaints (`0.60*Semantic + 0.25*Geo + 0.15*Temporal`) into `IncidentGroup` clusters (`INC-*`) while preserving every citizen's unique `GRV-*` tracking reference.
- **Proactive SLA Reminders & Escalation:** Scans open tickets, sends `SLA_WARNING` reminders, and opens `L1_PREEMPTIVE` escalations before breaches materialize.

---

## 4. Main Features

- **Role-Based Portals:** Independent **Citizen**, **Officer**, and **Admin** interfaces protected by bcrypt password hashing, JWT authentication, and server-side RBAC.
- **Live Multilingual UI (`i18next`):** Instant switching between **English**, **मराठी**, and **हिंदी** across public and authenticated portals.
- **Downloadable & Printable Official Receipts:** Generates receipts with `GRV-*` ID, department, SLA deadline, and timestamps.
- **Evidence & Resolution Proof Attachments:** Secure upload/download (`PNG`, `JPG`, `WEBP`, `PDF`, `TXT`, up to 5 MB) for citizens and officers.
- **Feedback & Automatic Dispute Reopening:** Citizens can rate resolutions or file a dispute, which automatically reopens the grievance.
- **Chronic Recurrence & Bottleneck Insights:** Aggregates historical and live complaints by category, district, and department.
- **LangGraph Trace & Webhook Inspector:** Admin modal to inspect all 8 agent spans and simulated webhook payloads (`MOCK-WEBHOOK-*`).
- **Official Meta WhatsApp Cloud API Integration:** Real WhatsApp mobile app grievance registration connected directly to the same central `grievances` table (`submission_channel = WHATSAPP`), with HMAC-SHA256 webhook verification, Marathi/Hindi/English guided flow, explicit confirmation gate, and delivery status sync. See [WHATSAPP_INTEGRATION.md](WHATSAPP_INTEGRATION.md).
- **Interactive GPS Map & Anonymous Mode:** Leaflet pin-and-point map with real-time device GPS auto-detection plus zero-exposure anonymous reporting (`is_anonymous`, `verified_genuine_anon`, `anon_token_hash`).
- **Voice Call & Helpline Intake:** One-click Bolna.ai outbound AI voice call button and direct helpline buttons alongside the multilingual AI chat and form.

---

## 5. Portal Interfaces

### Citizen Portal (`/citizen/*`)
- **Dashboard (`/citizen/dashboard`):** Real-time complaint KPIs, status stepper, category distribution, and quick track.
- **AI Assistant (`/citizen/chat`):** Conversational Gemini + LangGraph assistant answering department/SLA/status questions and preparing drafts via text or voice.
- **Guided Submission (`/citizen/submit`):** Form with auto-classification, RAG precedents, editable translation preview, explicit confirmation gate, and printable receipt.
- **My Complaints & Tracking (`/citizen/complaints`, `/citizen/track/:reference`):** Chronological timeline, evidence upload, satisfaction rating, and dispute reopening.
- **Notifications (`/citizen/notifications`):** In-app, simulated email, and simulated WhatsApp delivery status.

### Officer Portal (`/officer/*`)
- **Operational Dashboard (`/officer/dashboard`):** Department SLA compliance, workload charts, priority distribution, and chronic recurrence hotspots.
- **Assigned Queue & Case Workspace (`/officer/complaints`, `/officer/complaints/:id`):** AI decision rationale, top-3 RAG precedents, status transitions, human review decisions, and resolution proof uploads.
- **Human Review Queue (`/officer/review`):** Dedicated queue for sensitive, identity-masked, and low-confidence cases.
- **Duplicate Incidents (`/officer/incidents`):** Review candidate clusters (`CONFIRMED`, `SEPARATED`, `FALSE_POSITIVE`) while keeping individual IDs intact.
- **SLA & Escalations (`/officer/escalations`):** One-click **Proactive SLA Breach Scan** (`POST /api/v1/ai/sla-scan`).

### Admin Portal (`/admin/*`)
- **Admin Dashboard (`/admin/dashboard`):** System-wide metrics, department bottlenecks, and chronic recurrence insights.
- **User, Department, Category, Policy & SLA Management:** Full CRUD + official CSV import (`department_directory.csv`, `grievance_category_master.csv`, `mock_grievance_history.csv`).
- **AI Agents Monitor (`/admin/agents`):** Live agent status, redacted `agent_traces`, clickable `workflow_id` 8-agent inspector modal, and simulated webhook dispatch log.
- **Immutable Audit Logs (`/admin/audit`):** Searchable log of all `AI_SYSTEM` and human actor actions.

---

## 6. Eight Specialized AI Agents

| # | Agent | Module | Responsibility |
| :--- | :--- | :--- | :--- |
| 1 | **Intake Agent** | `backend/app/agents/intake_agent.py` | Multilingual normalization (`en`/`mr`/`hi`), missing-info detection, clarification questions, draft creation |
| 2 | **Classification Agent** | `backend/app/agents/classification_agent.py` | Maps complaints strictly to `C001`–`C030` & `D001`–`D020` with confidence score & explanation |
| 3 | **RAG Agent** | `backend/app/agents/rag_agent.py` | Vector search over 800 `HistoricalCase` rows as supporting evidence only |
| 4 | **Duplicate Agent** | `backend/app/agents/duplicate_agent.py` | Semantic + Geographic + Temporal clustering while preserving every individual `GRV-*` ID |
| 5 | **Policy Agent** | `backend/app/agents/policy_agent.py` | Deterministic gatekeeper for `is_sensitive`, `hide_identity`, and confidence threshold (`>= 0.75`) |
| 6 | **Predictive Agent** | `backend/app/agents/predictive_agent.py` | Evaluates SLA breach risk from department SLAs & historical resolution durations |
| 7 | **Action Agent** | `backend/app/agents/action_agent.py` | Idempotent officer assignment, incident linking, pre-emptive escalation, notifications, & `AI_SYSTEM` audit logs |
| 8 | **Supervisor Agent** | `backend/app/agents/supervisor_agent.py` | Validates workflow state, enforces human-review gates, and manages LangGraph checkpointing |

---

## 7. System Architecture Diagram

```mermaid
flowchart LR
    Citizen["Citizen / Officer / Admin Browser<br/>(React 19 + Vite + Tailwind + i18next)"] -->|"/api/v1/* (JWT + RBAC)"| FastAPI["FastAPI Backend<br/>(backend/app/main.py)"]
    FastAPI --> Auth["JWT & Role Guards<br/>(bcrypt + SQLAlchemy)"]
    FastAPI --> LangGraph["8-Agent LangGraph Pipeline<br/>(MemorySaver Checkpointer)"]
    LangGraph --> Gemini["Google Gemini API<br/>(gemini-3.5-flash-lite)"]
    LangGraph --> VectorStore["FAISS / NumPy Vector Store<br/>(800 Historical Cases)"]
    FastAPI --> DB[("PostgreSQL / SQLite<br/>(Alembic Migrations)")]
    LangGraph --> Trace["Redacted AgentTrace +<br/>Langfuse Observability"]
```

---

## 8. AI Workflow Diagram

```mermaid
flowchart TD
    A["Citizen Text / Voice Input"] --> B["1. Intake Agent<br/>(LangDetect & Missing Fields)"]
    B --> C["2. Classification Agent<br/>(C001-C030 Master Sheet)"]
    C --> D["3. RAG Agent<br/>(Top-k Historical Precedents)"]
    D --> E["4. Duplicate Agent<br/>(Geo + Temporal + Semantic)"]
    E --> F["5. Policy Agent<br/>(Sensitive / Confidence Gate)"]
    F -->|"Sensitive OR Confidence < 0.75"| G["Human Review Gate<br/>(AWAITING_REVIEW)"]
    F -->|"Routine & Confident"| H["6. Predictive Agent<br/>(SLA Risk Scoring)"]
    G --> H
    H --> I["7. Action Agent<br/>(Idempotent DB & Notifications)"]
    I --> J["8. Supervisor Agent<br/>(Final Validation & Trace)"]
```

---

## 9. Technology Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, Lucide React, React Router, Axios, React Hook Form, Zod, Recharts, i18next, Playwright
- **Backend:** Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PostgreSQL / SQLite, PyJWT, bcrypt, Pytest
- **AI & Observability:** Google Gemini (`google-genai`), LangGraph, FAISS (`faiss-cpu` with NumPy fallback), Langfuse

---

## 10. Repository Structure

```text
Grievance360-AI/
├── .github/
│   ├── ISSUE_TEMPLATE/          # Bug, Feature, AI Agent, and UI/UX issue templates
│   └── workflows/ci.yml         # Frontend lint/build & Backend pytest CI
├── backend/
│   ├── alembic/                 # Alembic migration environment & versions
│   ├── app/
│   │   ├── agents/              # 8 modular AI agents
│   │   ├── api/v1/              # Versioned REST API router
│   │   ├── core/                # Config, database, JWT security, RBAC deps
│   │   ├── llm/                 # Gemini client + prompt-injection sanitizer
│   │   ├── models/              # SQLAlchemy ORM entities
│   │   ├── observability/       # Redacted AgentTrace + Langfuse wrapper
│   │   ├── orchestration/       # LangGraph StateGraph & typed workflow state
│   │   ├── rag/                 # Vector store over mock_grievance_history.csv
│   │   ├── schemas/             # Pydantic request/response DTOs
│   │   └── services/            # Platform logic, dataset importer, seeders
│   ├── tests/                   # Pytest suite (auth, RBAC, 8 agents, workflows)
│   └── requirements.txt
├── data/
│   ├── raw/                     # Official synthetic CSV datasets
│   ├── processed/               # Vector index artifacts
│   └── uploads/                 # Attachment upload directory (ignored in Git)
├── docs/                        # Team & branch governance documentation
├── frontend/
│   ├── e2e/                     # Playwright end-to-end portal tests
│   ├── src/
│   │   ├── components/          # Shared layouts, navigation, badges, charts
│   │   ├── context/             # AuthContext
│   │   ├── i18n/                # English, Marathi, Hindi translations
│   │   ├── lib/                 # Axios API client & UTC/receipt helpers
│   │   ├── pages/               # Public, Citizen, Officer, Admin pages
│   │   └── types/               # TypeScript interfaces
│   └── package.json
├── .env.example                 # Environment variable template (no secrets)
├── .gitignore
├── CONTRIBUTING.md
├── LICENSE
└── README.md
```

---

## 11. Installation & Local Setup

### Prerequisites
- Python **3.11+**
- Node.js **20+** and `npm`
- PostgreSQL (optional for local dev; SQLite is configured by default)

### Environment Variables
Copy `.env.example` to `.env` in the repository root and configure your keys (never commit `.env`):

```env
SECRET_KEY=replace-with-a-long-random-secret-key
DATABASE_URL=sqlite:///backend/grievance360.db
GEMINI_API_KEY=your-google-gemini-api-key
GEMINI_MODEL=gemini-3.5-flash-lite
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=https://cloud.langfuse.com
```

### Backend Setup & Database Migrations

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

pip install -r backend/requirements.txt

cd backend
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

- **Swagger API Documentation:** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/api/v1/health`

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

- **Application URL:** `http://localhost:5173/`

---

## 12. API Documentation

All endpoints are served under `/api/v1` and documented interactively at `/docs`:
- **Auth:** `POST /auth/register`, `POST /auth/verify-otp`, `POST /auth/login`, `GET /auth/me`
- **Public:** `GET /health`, `GET /public/services`, `POST /public/track`, `POST /public/contact`
- **AI & Workflows:** `POST /ai/chat`, `POST /ai/analyze`, `POST /ai/clarify`, `POST /ai/sla-scan`, `GET /ai/workflows/{workflow_id}`, `GET /ai/workflows/{workflow_id}/traces`
- **Grievances:** `POST /grievances/draft`, `POST /grievances`, `GET /grievances`, `GET /grievances/{id}`, `PATCH /grievances/{id}/status`, `POST /grievances/{id}/review`, `POST /grievances/{id}/assign`, `POST /grievances/{id}/attachments`, `POST /grievances/{id}/feedback`, `POST /grievances/{id}/dispute`
- **Incidents, Escalations & Analytics:** `GET /incidents`, `POST /incidents/{id}/review`, `GET /escalations`, `GET /analytics/overview`, `GET /analytics/hotspots`
- **Admin:** `GET /admin/users`, `POST /admin/officers`, `GET /admin/departments`, `GET /admin/categories`, `GET /admin/policies`, `GET /admin/slas`, `GET /admin/agent-traces`, `GET /admin/webhooks`, `GET /admin/audit-logs`, `POST /admin/datasets/import`
- **Health & Database:** `GET /health`, `GET /health/db`
- **WhatsApp Cloud API:** `GET/POST /whatsapp/webhook`, `GET /whatsapp/public-info`, `GET /whatsapp/status`, `GET /whatsapp/connection-status`, `GET /whatsapp/conversations`, `GET /whatsapp/conversations/{id}/messages`, `POST /whatsapp/grievance/start`, `POST /whatsapp/grievance/confirm`, `POST /whatsapp/grievance/cancel`, `GET /whatsapp/grievance/track/{reference}`, `POST /whatsapp/send`, `POST /whatsapp/send-message`, `POST /whatsapp/toggle`
- **Voice Call (Bolna.ai):** `POST /voice/*` endpoints mounted in `backend/app/api/v1/voice_router.py`

---

## 13. HackFusion 4.0 Extensions (All 7 Implemented) & Official Policy Packs (V2–V4)

All **7 required HackFusion 4.0 extensions** are built, tested (`31/31` passing pytest across core, extensions, policy packs, and WhatsApp Cloud API), and accessible in a single interactive **Integrity Lab (`01–07`)** at `/extensions` (from Citizen, Officer, and Admin portals):

| Extension | Capability | Key Endpoints |
| :--- | :--- | :--- |
| **01. Live Policy & Schema Changes** | Loads official `V2`, `V3`, `V4` CSV packs (`D001–D028`, `C001–C060`, `fields.csv`, `local_rules.csv`, `8,000` `policy_cases.csv`/ver) live without restart; strict ordering, constraint checks, idempotency | `GET /api/v1/extensions/policy/packs`, `POST /api/v1/extensions/policy/packs/{V2\|V3\|V4}/apply`, `GET /api/v1/extensions/policy/fields`, `POST /api/v1/extensions/policy/evaluate-cases` |
| **02. Prompt Injection Shield** | EN/MR/HI adversarial input scanner on complaints & retrieved RAG cases; blocks unauthorized actions while keeping genuine civic complaint flowing | `POST /api/v1/extensions/security/scan` |
| **03. Task Dependencies & Loop Guard** | Linked department tasks (`Water + Electricity` parallel, `Road` blocked), parent closure guard, and `A → B → A` loop detection escalating to Senior Officer | `GET/POST /api/v1/extensions/grievances/{id}/tasks`, `POST /api/v1/extensions/tasks/{id}/transfer` |
| **04. Field Verification & Anti-Spoofing** | SHA-256 + 64-bit dHash perceptual hash + EXIF timestamp/GPS check (`PLAUSIBLE_MATCH` / `SUSPICIOUS` / `UNCERTAIN`), always requiring human confirmation | `POST /api/v1/extensions/grievances/{id}/verify-photos` |
| **05. Silent Citizens & Offline Retry** | Persistent resumable drafts, `idempotency_key` deduplication on `POST /api/v1/grievances`, and reminders (*silence never counts as closure*) | `GET/POST /api/v1/extensions/drafts`, `POST /api/v1/extensions/reminders/scan` |
| **06. Recurring vs Burst Hotspots** | Distinguishes short bursts (`<14d`, single incident) from recurring systemic defects across months with cited IDs and preventive recommendations | `GET /api/v1/extensions/hotspots/recurring` |
| **07. Simulated Clock & Escalations** | One-click simulated clock advance with idempotent `L0 Duty → L1 Supervisor → L2 Senior → L3 Human Intervention` escalations | `GET /api/v1/extensions/clock`, `POST /api/v1/extensions/clock/advance` |

See [DEMO_PLAYBOOK.md](DEMO_PLAYBOOK.md) for the exact step-by-step judging script.

### Submission Links (Update before final submission)
- **Public Observability Trace Link (Langfuse):** [View Live Policy Gate Trace on Langfuse](https://cloud.langfuse.com/project/cmy9773lk01toad0eoxc1vzoy/traces/702c4c808da1bc2e231695473c43f343?observation=f015ba2c891e9386) *(Project: `Grievance360-AI` — [All Traces](https://cloud.langfuse.com/project/cmy9773lk01toad0eoxc1vzoy/traces))*
- **Demo Walkthrough Video (2–5 min):** `[ADD_DEMO_VIDEO_URL]`

## 14. Live Production Deployment

| Component | Platform | Live URL / Details |
| :--- | :--- | :--- |
| **Frontend** | **Vercel** (`frontend/`, Vite) | https://grievance360-ai.vercel.app/ (`VITE_API_BASE_URL=https://grievance360-backend.onrender.com/api/v1`) |
| **Backend API** | **Render** (`backend/`, Python 3.11.11) | https://grievance360-backend.onrender.com ([Swagger Docs](https://grievance360-backend.onrender.com/docs)) |
| **Database** | **Neon PostgreSQL** (TLS + `psycopg`) | `GET /api/v1/health/db` — Single source of truth for Web & WhatsApp grievances |
| **WhatsApp Webhook** | **Meta Cloud API (`v21.0`)** | `https://grievance360-backend.onrender.com/api/v1/whatsapp/webhook` (verified, `messages` subscribed) |
| **Deployment Configs** | Repository Files | [render.yaml](render.yaml), [frontend/vercel.json](frontend/vercel.json), [backend/.env.example](backend/.env.example), [frontend/.env.example](frontend/.env.example) |

## 15. Screenshots

| Public Portal Home | Citizen Dashboard |
| :---: | :---: |
| ![Public Portal](docs/screenshots/01_home.png) | ![Citizen Dashboard](docs/screenshots/02_citizen_dashboard.png) |

| Officer Operations Dashboard | Integrity Lab (Extensions 01–07) |
| :---: | :---: |
| ![Officer Dashboard](docs/screenshots/03_officer_dashboard.png) | ![Integrity Lab](docs/screenshots/04_integrity_lab.png) |

---

## 16. Contributors

| Role | Name | GitHub |
| :--- | :--- | :--- |
| **Project Leader / Founder** | **Abhay Tak** | [@Abh234](https://github.com/Abh234) |
| **Contributor** | **Shivam Kapate** | [@shivam-kapate](https://github.com/shivam-kapate) |
| **Contributor** | **Onkar Nagargoje** | [@Onkarnagargoje](https://github.com/Onkarnagargoje) |

See [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/TEAM_AND_BRANCH_STRATEGY.md](docs/TEAM_AND_BRANCH_STRATEGY.md) for branching, PR workflow, and issue guidelines.

---

## 17. Future Enhancements

- Native cloud object storage (S3/GCS) for grievance attachments and resolution proof.
- Whisper/Sarvam server-side speech-to-text for offline regional dialect transcription.
- Live SMTP email delivery hooks and switching Meta WhatsApp app from Development to Live mode.
- Automated Playwright visual regression suite in CI.

---

## 18. License & Acknowledgements

Licensed under the [MIT License](LICENSE).  
Inspired by citizen-centric digital public grievance workflows and built with FastAPI, React, LangGraph, Google Gemini, FAISS, and Langfuse.
