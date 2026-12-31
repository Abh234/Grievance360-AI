# Team Governance, Branch Strategy & GitHub Organization Guide

## 1. Proposed Responsibility Allocation (Configurable)

> **Note:** The allocation below is a *proposed* division of work for team planning and is configurable per sprint.

| Developer | GitHub | Proposed Focus Area | Primary Scope |
| :--- | :--- | :--- | :--- |
| **Abhay Tak** | [@Abh234](https://github.com/Abh234) | Project Lead & AI Architecture | System architecture, 8-agent LangGraph orchestration, Gemini/FAISS integration, final PR review, repository governance |
| **Shivam Kapate** | [@shivam-kapate](https://github.com/shivam-kapate) | Frontend & UI/UX | Citizen Portal, Officer Portal, Admin Portal, responsive Tailwind UI, i18n (EN/MR/HI), Axios API integration |
| **Onkar Nagargoje** | [@Onkarnagargoje](https://github.com/Onkarnagargoje) | Backend & Database | FastAPI endpoints, SQLAlchemy models, Alembic migrations, JWT + RBAC, Pytest suite |

---

## 2. Branch Strategy & Protection Rules

| Branch | Purpose | Protection Recommendation |
| :--- | :--- | :--- |
| `main` | Stable, verified release code | Require PR, >= 1 approving review, passing CI (`Frontend Lint & Build` + `Backend Tests`), no direct push, no force-push |
| `develop` | Integration branch for team features | Require passing CI checks on PRs from `feature/*` |
| `feature/frontend` | React UI/UX & portal pages | Open PR into `develop` when ready |
| `feature/backend` | FastAPI APIs, auth, & services | Open PR into `develop` when ready |
| `feature/ai-agents` | LangGraph, 8 agents, RAG & policy | Open PR into `develop` when ready |
| `feature/database` | Models, Alembic migrations & datasets | Open PR into `develop` when ready |

---

## 3. Personal Collaborators vs. GitHub Organization Teams

### Option A: Personal Repository Collaborators (`Abh234/Grievance360-AI`)
- **How it works:** In a personal GitHub repo (`Settings -> Collaborators`), you invite `@shivam-kapate` and `@Onkarnagargoje` directly as collaborators.
- **Pros:** Fast, zero setup overhead, works immediately on a personal account.
- **Limitations:** No nested team mentions (`@org/team`), no org-wide role templates, and ownership stays tied to one personal account.

### Option B: GitHub Organization & Team (Recommended for Formal Teams)
- **Organization Name:** `Team  Tradent`
- **Team Name:** `Development Team`
- **Members:** Abhay Tak (`@Abh234`), Shivam Kapate (`@shivam-kapate`), Onkar Nagargoje (`@Onkarnagargoje`)
- **Pros:** Centralized permissions (`Write` / `Maintain` / `Admin`), `@team` PR review requests, `CODEOWNERS` support, and organization-level audit logs.
- **Note:** No organization or invitations are created automatically; create the organization manually on GitHub only when you are ready to transfer or host under `Team  Tradent`.

