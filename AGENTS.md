# AI SMART BUS - PROJECT INSTRUCTIONS

## 1. Project Overview
Build an AI-powered Bus Booking and Fleet Management Platform.

Primary business requirements:
- docs/BUSINESS_ANALYSIS.md

Always read and follow this document before making project decisions.

## 2. Technology Direction
- Frontend: React + TypeScript
- UI: Tailwind CSS + shadcn/ui
- Backend: Python + FastAPI
- Database: PostgreSQL
- ORM: SQLAlchemy
- Migrations: Alembic
- AI integration: LLM API
- Deployment: Docker
- Version control: Git + GitHub

Do not install packages or implement technologies before architecture approval.

## 3. IDE Responsibilities

### Cursor
- Business analysis
- System architecture
- Database design
- Backend development
- REST API
- Business logic
- AI integration
- Backend testing
- Frontend/backend integration

### Google Antigravity
- UI/UX design
- Design system
- Frontend development
- Responsive layouts
- Frontend components

Antigravity should primarily work inside frontend/.

Do not let both IDEs edit the same files simultaneously.

## 4. Git Rules
- analysis: analysis, planning and documentation only.
- develop: application development.
- Never implement application code on analysis.
- Commit completed work by module.
- Never force push.
- Do not delete branches without approval.

## 5. Critical Business Rules
- AI-generated schedules are suggestions requiring human approval.
- AI must not autonomously modify confirmed schedules.
- AI must not autonomously cancel bookings.
- AI must not authorize payments.
- Prevent vehicle scheduling conflicts.
- Prevent driver scheduling conflicts.
- Enforce role-based permissions.

## 6. Development Rules
- Follow approved requirements.
- Do not invent business rules.
- Ask questions when requirements are unclear.
- Write modular, maintainable code.
- Validate inputs and handle errors.
- Add tests for important business logic.
- Keep API documentation updated.
- Never expose secrets or API keys.

## 7. Working Method
- Work in small, reviewable phases.
- Explain important decisions.
- Do not modify unrelated files.
- Do not overwrite another agent's unfinished work.
- Coordinate API contracts before integration.
- Report changed files after each task.

## 8. Code Navigation with Graphify (token efficiency)
- A code knowledge graph is kept outside the repo at
  `%USERPROFILE%\.graphify\ai-smart-bus\graphify-out\` (AST only, no LLM).
  Run it as `python -I -m graphify` from `%USERPROFILE%\.graphify-venv`
  (`graphify.exe` is blocked on this machine); set `GRAPHIFY_OUT` or pass `--graph`.
- Before searching or reading many files, query the graph first:
  `def`, `callers`, `affected`, `importers`, `outline`; `query --budget 600` for broad questions.
- Read only the files and line ranges the graph points to.
- Verify graph results in the real source before editing. Do not fully trust
  `INFERRED` or `AMBIGUOUS` edges, or paths through hubs such as `User`.
- The graph misses calls made through module-level service instances
  (e.g. `refund_service.update_status`): confirm with a scoped grep.
- Frontend ↔ backend calls go over HTTP and are not in the graph: check
  `docs/API_INTEGRATION_CONTRACT.md` and the endpoint files by hand.
- At session start compare "Built from commit" in GRAPH_REPORT.md with `git rev-parse HEAD`;
  after code changes refresh with
  `extract . --code-only --exclude .agent --exclude .agents --exclude docs/audit --out <graph dir>`.
- Never load `graph.json` into context. Details: `docs/graphify/`.
