# Step 1.2 — Project Scope, Roles & Design System

## Objective
Transform the traditional citizen complaint submission and tracking workflow into an intelligent, multilingual, proactive, and auditable grievance redressal ecosystem named **Grievance360 AI**.

## Application Model
One responsive React web application serving **three independent role-based portals**, backed by one FastAPI backend, one PostgreSQL database, and one LangGraph multi-agent orchestration layer.

| Portal | Audience | Purpose | Primary UX Pattern |
| --- | --- | --- | --- |
| **Citizen** | Public users | Submit (AI chat/voice or form), confirm, track, give feedback, dispute | Simple guided flows, cards, clear timeline |
| **Officer** | Department officers | Review queues, inspect AI evidence, handle duplicates & SLAs, resolve | High-density operational dashboard, filterable tables, case workspace |
| **Admin** | Authorized admins | Manage users, departments, categories/CSV, policies, SLAs, traces & audit | Management tables, versioned forms, analytics & immutable audit logs |

## Languages Supported
- English (`en`)
- Marathi (`mr` — मराठी)
- Hindi (`hi` — हिन्दी)
- Original complaint text is always preserved alongside editable translations.

## Design Tokens
| Token | Value |
| --- | --- |
| Primary Navy | `#12345A` |
| Secondary Blue | `#2563EB` |
| Saffron Accent | `#F59E0B` |
| Background / Surface | `#F5F7FA` / `#FFFFFF` |
| Text | `#172033` |
| Success / Warning / Danger | `#15803D` / `#D97706` / `#DC2626` |
| Typography | `Inter`, `Noto Sans Devanagari` |

## Mandatory Safety Rules
1. Never submit a grievance before **explicit citizen confirmation**.
2. Sensitive cases (`is_sensitive = true`) must **never** be automatically closed.
3. AI must **never** automatically reject a grievance or determine legal liability.
4. Low-confidence cases must route to **human review**.
5. Identity-hiding flags (`hide_identity = true`) must be enforced server-side.
6. Retrieved RAG cases are **supporting evidence**, never final authority.
7. Duplicate grouping must **never** delete or merge individual grievance IDs.
8. A citizen **dispute** must automatically **reopen** the complaint.
9. Every AI action must be audited with `actor = AI_SYSTEM`.
10. Human reviewers must be able to override/correct AI recommendations.
