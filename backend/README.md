# AI Smart Bus - Backend (Phase 1)

## Setup (Windows)

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Edit .env with your PostgreSQL credentials.
# SECRET_KEY is required for every runtime: use a local random value of at least
# 32 characters. Never commit .env or reuse a production secret locally.
```

## Run
```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Endpoints
- GET http://127.0.0.1:8000/health
- GET http://127.0.0.1:8000/api/v1/health
- Docs: http://127.0.0.1:8000/api/v1/docs

## Migrations
```bash
alembic upgrade head
alembic revision --autogenerate -m "message"
```
