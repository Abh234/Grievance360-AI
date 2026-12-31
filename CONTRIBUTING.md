# Contributing to Grievance360 AI

Thank you for contributing to **Grievance360 AI** (*From Complaint Submission to Intelligent Resolution*).

## 1. Clone the Repository

```bash
git clone https://github.com/Abh234/Grievance360-AI.git
cd Grievance360-AI
```

## 2. Branch Strategy

We use a structured multi-branch workflow:

- `main` — Stable, production-ready branch (protected; merges only via approved Pull Requests).
- `develop` — Integration branch where completed feature branches are combined and tested.
- `feature/frontend` — Citizen, Officer, and Admin React UI/UX work.
- `feature/backend` — FastAPI routes, auth, RBAC, and service logic.
- `feature/ai-agents` — LangGraph orchestration, 8 AI agents, Gemini & FAISS RAG.
- `feature/database` — SQLAlchemy models, Alembic migrations, and CSV dataset importers.

Create a new feature branch from `develop`:

```bash
git checkout develop
git pull origin develop
git checkout -b feature/<your-topic>
```

## 3. Commit Guidelines

Write clear, concise commit messages using conventional prefixes:

- `feat:` — New feature (e.g., `feat: add attachment upload endpoint`)
- `fix:` — Bug fix (e.g., `fix: convert UTC timestamps to local time`)
- `docs:` — Documentation updates
- `test:` — Adding or updating Pytest / Playwright tests
- `refactor:` — Code cleanup without changing behavior

## 4. Submitting a Pull Request

1. Ensure no secrets, `.env` files, or `.db` files are staged (`git status`).
2. Run local checks before pushing:
   - **Backend:** `cd backend && pytest tests -q`
   - **Frontend:** `cd frontend && npm run lint && npm run build`
3. Push your branch and open a Pull Request targeting `develop` (or `main` for release merges).
4. Link any related GitHub Issue in the PR description (`Closes #<issue-number>`).

## 5. Code Quality Standards

- **Never** commit API keys, passwords, JWT secrets, or real citizen PII.
- **Safety Rules:** Never bypass the Policy Agent (`SENSITIVE_NEVER_AUTO_CLOSE`), never allow AI to auto-reject grievances, and preserve unique citizen `reference_number` values during duplicate clustering.
- **Backend:** Type-hint all FastAPI schemas with Pydantic and keep business logic modular under `backend/app/services/` and `backend/app/agents/`.
- **Frontend:** Keep TypeScript strict (`tsc -b`), pass `npm run lint` (`oxlint`), and reuse shared components/formatters in `frontend/src/lib/api.ts`.

## 6. Issue Reporting & Review Process

- Use the templates in `.github/ISSUE_TEMPLATE/` for **Bug Reports**, **Feature Requests**, **AI Agent Improvements**, and **UI/UX Improvements**.
- All PRs require passing CI checks (`frontend` lint/build + `backend` Pytest) and at least one peer review before merging into `main`.

