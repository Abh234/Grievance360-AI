# Step 1.7 — Backend API Plan (`/api/v1`)

| Method | Endpoint | Purpose | Auth / Role |
| --- | --- | --- | --- |
| GET | `/health` | Service health & AI mode | Public |
| POST | `/api/v1/auth/register` | Register citizen account | Public |
| POST | `/api/v1/auth/login` | Login & issue JWT | Public |
| POST | `/api/v1/auth/verify-otp` | Verify mock OTP | Public |
| GET/PATCH | `/api/v1/auth/me` | View/update current user | Authenticated |
| POST | `/api/v1/grievances/draft` | Generate editable draft (no DB submit) | Authenticated |
| POST | `/api/v1/grievances` | Submit confirmed grievance (`confirmed=true`) | Authenticated |
| GET | `/api/v1/grievances` | Filterable, paginated queue/history | RBAC-scoped |
| GET | `/api/v1/grievances/{id}` | Detailed workspace with masked PII | Owner / Officer / Admin |
| GET | `/api/v1/grievances/track/{reference}` | Protected tracking timeline | Owner / Officer / Admin |
| POST | `/api/v1/grievances/{id}/assign` | Authorized assignment w/ idempotency | Officer / Admin |
| PATCH | `/api/v1/grievances/{id}/status` | Validated state machine transition | Officer / Admin |
| POST | `/api/v1/grievances/{id}/review` | Human review (Approve / Reject AI / Escalate) | Officer / Admin |
| POST | `/api/v1/grievances/{id}/resolution` | Propose resolution to citizen | Officer / Admin |
| POST | `/api/v1/grievances/{id}/feedback` | Mark satisfied / dissatisfied | Owner / Admin |
| POST | `/api/v1/grievances/{id}/dispute` | Register dispute & auto-reopen | Owner / Admin |
| POST | `/api/v1/grievances/{id}/attachments` | Validated file upload outside web root | Owner / Officer / Admin |
| GET | `/api/v1/incidents` | Candidate/confirmed incident groups | Officer / Admin |
| POST | `/api/v1/incidents/{id}/review` | Confirm / separate / false positive | Officer / Admin |
| GET | `/api/v1/escalations` | SLA escalation queue | Officer / Admin |
| GET | `/api/v1/analytics/overview` | Live dashboard KPIs & charts | Officer / Admin |
| GET | `/api/v1/admin/audit-logs` | Search immutable human + AI audit logs | Officer / Admin |
| GET | `/api/v1/admin/agent-traces` | Redacted Langfuse-ready traces | Officer / Admin |
| GET/PATCH | `/api/v1/admin/users` | Manage accounts, roles & status | Admin |
| GET/POST | `/api/v1/admin/departments` | Manage department directory | Admin |
| GET/POST | `/api/v1/admin/categories` | Manage categories & policy flags | Admin |
| GET/POST | `/api/v1/admin/datasets/*` | Inspect & import official CSV files | Admin |
| GET/PATCH | `/api/v1/admin/policies` | Versioned policy thresholds | Admin |
| GET/POST | `/api/v1/admin/sla-rules` | Configured department/category SLAs | Admin |
