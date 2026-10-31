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
