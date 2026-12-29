# Step 1.5 — Repository Structure Plan

```text
grievance360-ai/
├── frontend/
│   ├── src/
│   │   ├── components/         # Reusable UI, tables, badges, charts, dialogs
│   │   ├── layouts/            # PublicLayout, PortalLayout (Citizen/Officer/Admin)
│   │   ├── pages/
│   │   │   ├── public/         # /, /about, /services, /contact, /login, /register, /verify-otp
│   │   │   ├── citizen/        # dashboard, submit, chat, complaints, track/:ref, notifications, feedback, profile
│   │   │   ├── officer/        # dashboard, complaints, complaints/:id, review, incidents, escalations, reports, profile
│   │   │   └── admin/          # dashboard, users, departments, categories, policies, slas, agents, analytics, audit, settings
│   │   ├── routes/             # ProtectedRoute with role guard
│   │   ├── services/           # Axios client & API helpers
│   │   ├── i18n/               # en, mr, hi translations
│   │   ├── hooks/              # AuthContext & shared hooks
│   │   └── lib/                # Design tokens & validation schemas
│   ├── index.html              # Loads Inter + Noto Sans Devanagari
│   ├── package.json
│   └── vite.config.ts
├── backend/
│   ├── app/
│   │   ├── api/v1/             # auth, grievances, departments, incidents, escalations, admin
│   │   ├── core/               # config, database, security (bcrypt/JWT), permissions (RBAC)
│   │   ├── models/             # SQLAlchemy models (21+ tables, UUID PKs)
│   │   ├── schemas/            # Pydantic request/response models
│   │   ├── services/           # state_machine, audit_service, notification_service, dataset_importer
│   │   ├── agents/             # intake, classification, rag, duplicate, policy, predictive, action, supervisor
│   │   ├── workflows/          # Typed workflow state & conditional routing
│   │   ├── rag/                # Embeddings, FAISS store, retrieval
│   │   ├── observability/      # Langfuse client with PII redaction
│   │   └── main.py
│   ├── tests/                  # Pytest unit, RBAC, safety & 3 demo scenarios
│   └── requirements.txt
├── data/
│   ├── raw/                    # Untouched official CSVs
│   └── processed/              # Validated snapshots & generated vector index (gitignored)
├── scripts/                    # Dataset inspection & import scripts
├── docs/                       # Architecture, API, schema & demo docs
├── .env.example
├── .gitignore
└── README.md
```
