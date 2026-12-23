"""Paths, run state and the mandatory database guard for the E2E tools (TASK 27 Phase 9).

Every E2E backend module imports this first and calls ``require_test_database()``
*before* importing the application, and ``verify_app_engine()`` right after it.
Seed and cleanup write and delete rows, so a tool that cannot prove it is on a
dedicated test database stops before touching anything.

Rules (all must hold):
- ``DATABASE_URL`` is set explicitly in the environment (``run-backend.ps1`` does it);
- the database name ends with ``_test`` and is not a protected name;
- the server confirms it with ``current_database()``;
- the application engine points at that same database;
- ``AI_PROVIDER`` is ``disabled``: the fake LLM installed by these tools is the only AI path.
"""

from __future__ import annotations

import json
import os
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent          # tests/e2e/backend
E2E_ROOT = HERE.parent                          # tests/e2e
REPO_ROOT = E2E_ROOT.parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
OUT = Path(os.environ.get("E2E_OUT") or (E2E_ROOT / "out")).resolve()
ACCOUNTS_FILE = OUT / "accounts.json"

PROTECTED_DATABASES = {"ai_smart_bus", "postgres", "template0", "template1"}

_verified_database: str | None = None


def _abort(message: str) -> None:
    sys.stderr.write(f"E2E DATABASE GUARD: {message}. Nothing was done.\n")
    raise SystemExit(2)


def require_test_database() -> str:
    """Stop unless DATABASE_URL names a dedicated *_test database, verified on the server."""
    global _verified_database
    if _verified_database:
        return _verified_database
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    raw = os.environ.get("DATABASE_URL", "").strip()
    if not raw:
        _abort("DATABASE_URL is not set (start the tools through tests/e2e/run-backend.ps1)")
    try:
        name = make_url(raw).database or ""
    except Exception:  # noqa: BLE001 - never echo the URL, it holds a password
        _abort("DATABASE_URL is not a valid database URL")
    if name in PROTECTED_DATABASES or not name.endswith("_test"):
        _abort(f"database {name!r} is not a dedicated *_test database")
    if os.environ.get("AI_PROVIDER") != "disabled":
        _abort("AI_PROVIDER must be 'disabled' (no real LLM call is allowed)")
    engine = create_engine(raw)
    try:
        with engine.connect() as conn:
            actual = conn.execute(text("select current_database()")).scalar()
    except Exception as exc:  # noqa: BLE001 - the message may contain the URL; print only the type
        _abort(f"cannot verify the database ({type(exc).__name__})")
    finally:
        engine.dispose()
    if actual != name:
        _abort(f"server reports current_database()={actual!r}, expected {name!r}")
    _verified_database = name
    return name


def verify_app_engine() -> None:
    """After importing the app: its engine must target the verified test database."""
    from app.db.session import engine

    if not _verified_database or engine.url.database != _verified_database:
        _abort(f"application engine targets {engine.url.database!r}, expected {_verified_database!r}")


def new_password() -> str:
    """A fresh random password for the seeded E2E accounts (test database only)."""
    return "E2e-" + secrets.token_urlsafe(18)


def save_accounts(data: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ACCOUNTS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def load_accounts() -> dict:
    if not ACCOUNTS_FILE.exists():
        return {}
    return json.loads(ACCOUNTS_FILE.read_text(encoding="utf-8"))


def out_path(name: str) -> str:
    OUT.mkdir(parents=True, exist_ok=True)
    return str(OUT / name)
