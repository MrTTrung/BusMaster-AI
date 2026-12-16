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

## First account
There is no user-management API yet. Create the first ADMIN on the server
(the password is asked with a hidden prompt and never printed):
```bash
python -m app.cli.create_user --email admin@your-company.vn --full-name "Admin" --role ADMIN
```

## Tests
Tests run only against a dedicated `*_test` database given in `TEST_DATABASE_URL`;
`tests/conftest.py` exits with code 4 otherwise (missing URL, the development
database from `.env`, or an `aura*` database).
```bash
export TEST_DATABASE_URL="postgresql+psycopg://USER:PASSWORD@localhost:5432/ai_smart_bus_test"
python -m pytest -q
```
See the root [README.md](../README.md) for the full setup.
