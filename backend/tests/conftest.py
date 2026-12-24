import os
import re
import secrets
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

# ---------------------------------------------------------------------------
# Test database guard.
#
# Tests write and delete rows, so they must never reach the development
# database configured in backend/.env. The suite only runs against the
# database named in TEST_DATABASE_URL, and only when that database is a
# dedicated "*_test" database. This module runs before any test module is
# imported, so the guard decides before app settings or the SQLAlchemy engine
# exist. Messages never include the password.
# ---------------------------------------------------------------------------

_KNOWN_DEV_DATABASES = {"ai_smart_bus"}
_FORBIDDEN_PREFIXES = ("aura",)


def _abort(reason: str) -> None:
    pytest.exit(f"Test database guard: {reason}", returncode=4)


def _dev_database_names() -> set[str]:
    """Database names configured for development in backend/.env, if any."""
    names = set(_KNOWN_DEV_DATABASES)
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if not env_file.is_file():
        return names
    for line in env_file.read_text(encoding="utf-8").splitlines():
        match = re.match(r"\s*(DATABASE_URL|POSTGRES_DB)\s*=\s*(.*)$", line)
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip().strip("'\"")
        if not value:
            continue
        if key == "POSTGRES_DB":
            names.add(value)
            continue
        try:
            database = make_url(value).database
        except ArgumentError:
            continue
        if database:
            names.add(database)
    return names


def _resolve_test_database_url() -> str:
    raw_url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not raw_url:
        _abort(
            "TEST_DATABASE_URL is not set. Point it at a dedicated test database, "
            "e.g. postgresql+psycopg://user:***@localhost:5432/ai_smart_bus_test"
        )
    try:
        url = make_url(raw_url)
    except ArgumentError:
        _abort("TEST_DATABASE_URL is not a valid database URL")
    database = (url.database or "").strip()
    safe_url = url.render_as_string(hide_password=True)
    if not database.endswith("_test"):
        _abort(f"database name must end with '_test' (got {safe_url})")
    if database.lower().startswith(_FORBIDDEN_PREFIXES):
        _abort(f"database {database!r} belongs to another project and is not allowed")
    if database in _dev_database_names():
        _abort(f"database {database!r} is the development database")
    return raw_url


def _verify_current_database(raw_url: str) -> None:
    expected = make_url(raw_url).database
    engine = create_engine(raw_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            actual = connection.execute(text("select current_database()")).scalar()
    except Exception as exc:  # connection details stay out of the message
        _abort(f"cannot connect to the test database ({type(exc).__name__})")
    finally:
        engine.dispose()
    if actual != expected:
        _abort(f"connected to {actual!r}, expected {expected!r}")


if "app.core.config" in sys.modules or "app.db.session" in sys.modules:
    _abort("app settings were imported before the guard; refusing to run")

_TEST_DATABASE_URL = _resolve_test_database_url()
_verify_current_database(_TEST_DATABASE_URL)


def _resolve_owner_url() -> str:
    """Enterprise Q-01 (RLS): the suite runs as the runtime role; setup and
    clean-up that must cross organizations use the owner role of the SAME
    test database (TEST_OWNER_DATABASE_URL)."""
    raw = os.environ.get("TEST_OWNER_DATABASE_URL", "").strip()
    if not raw:
        _abort(
            "TEST_OWNER_DATABASE_URL is not set: give the owner/migration role URL of the "
            "same *_test database (TEST_DATABASE_URL must be the runtime role)"
        )
    try:
        owner = make_url(raw)
    except ArgumentError:
        _abort("TEST_OWNER_DATABASE_URL is not a valid database URL")
    if owner.database != make_url(_TEST_DATABASE_URL).database:
        _abort("TEST_OWNER_DATABASE_URL must name the same database as TEST_DATABASE_URL")
    _verify_current_database(raw)
    return raw


def _verify_runtime_role(raw_url: str) -> None:
    """The app must connect as a role that RLS applies to (no superuser, no
    BYPASSRLS, owns no table); otherwise the RLS tests would prove nothing."""
    engine = create_engine(raw_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            row = connection.execute(text(
                "select r.rolsuper, r.rolbypassrls, r.rolcreaterole, r.rolcreatedb, "
                "(select count(*) from pg_class c join pg_namespace n on n.oid = c.relnamespace "
                " where n.nspname = 'public' and pg_has_role(current_user, c.relowner, 'USAGE')) "
                "from pg_roles r where r.rolname = current_user"
            )).one()
    finally:
        engine.dispose()
    superuser, bypass, createrole, createdb, owned = row
    if superuser or bypass or createrole or createdb or owned:
        _abort(
            "TEST_DATABASE_URL must use the runtime role (no superuser/BYPASSRLS/CREATEROLE/"
            "CREATEDB, owning no table); see docs/deployment/DATABASE_ROLES_RLS.md"
        )


_TEST_OWNER_DATABASE_URL = _resolve_owner_url()
_verify_runtime_role(_TEST_DATABASE_URL)
os.environ["TEST_OWNER_DATABASE_URL_VERIFIED"] = "1"

# Environment variables take precedence over backend/.env in app.core.config,
# so the app engine and SessionLocal are built against the test database.
os.environ["DATABASE_URL"] = _TEST_DATABASE_URL

# Tests must never depend on a developer or production secret. This value is
# generated for the test process only and is supplied through the environment
# configuration consumed by app.core.config.
os.environ["APP_ENV"] = "test"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
os.environ["BACKEND_CORS_ORIGINS"] = (
    '["http://localhost:3000","http://127.0.0.1:3000"]'
)


def pytest_sessionstart(session):
    """Re-check after settings load: the app engine must target the test DB."""
    from app.db.session import engine

    expected = make_url(_TEST_DATABASE_URL).database
    if engine.url.database != expected:
        _abort(f"app engine targets {engine.url.database!r}, expected {expected!r}")
    with engine.connect() as connection:
        actual = connection.execute(text("select current_database()")).scalar()
    if actual != expected:
        _abort(f"app engine connected to {actual!r}, expected {expected!r}")

    # Module-level TestClient instances do not run the startup hook, so the
    # audit trail is configured here (requires the test DB at alembic head).
    from app.services.audit import configure_audit

    configure_audit(engine, "test")

    # Enterprise Q-01: data factories open SessionLocal() directly. Give those
    # sessions the default organization; request sessions (get_db) clear it and
    # take the organization from the signed-in account instead.
    from app.core.tenancy import ORG_KEY, organization_id_for_code
    from app.db.session import SessionLocal

    with SessionLocal() as probe:
        default_org = organization_id_for_code(probe, "default")
    if default_org is None:
        _abort("the test database has no 'default' organization; run alembic upgrade head")
    SessionLocal.configure(info={ORG_KEY: default_org})
    session.config._default_organization_id = default_org
    with engine.connect() as connection:
        session.config._audit_started_at = connection.execute(
            text("select clock_timestamp()")
        ).scalar()


def pytest_sessionfinish(session, exitstatus):
    """Remove audit rows this run wrote, so the test DB returns to its baseline.

    This clean-up only ever runs against the verified test database; the
    application itself has no API that deletes audit rows (D-16).
    """
    started_at = getattr(session.config, "_audit_started_at", None)
    if started_at is None:
        return
    # The runtime role cannot delete audit rows (append-only grant): use the owner.
    engine = create_engine(_TEST_OWNER_DATABASE_URL)

    with engine.begin() as connection:
        if connection.execute(text("select to_regclass('public.audit_logs')")).scalar():
            connection.execute(
                text("delete from audit_logs where occurred_at >= :t"), {"t": started_at}
            )


@pytest.fixture(autouse=True)
def _reset_login_limiter():
    """Failed-login counters are process-wide; isolate every test from the others."""
    from app.core.rate_limit import login_limiter
    from app.services.account import register_limiter

    login_limiter.clear()
    register_limiter.clear()
    yield
    login_limiter.clear()
    register_limiter.clear()


@pytest.fixture(autouse=True)
def _isolate_ai():
    """No test may reach a real AI provider, whatever the environment says (TASK 23).

    The provider is set to 'gemini' WITHOUT a key, so the real dependency
    always stops with 503 before any network call; tests that exercise AI
    override get_llm_client with a fake or use httpx.MockTransport. The
    duplicate-request cache is off by default so tests that send the same text
    twice still see two calls; the dedup tests switch it on themselves.
    Limiters, usage counters and the cache are process-wide: reset them.
    Plain attribute assignment (not monkeypatch) so a test calling
    monkeypatch.undo() cannot bring the real key back.
    """
    from app.core.config import settings
    from app.services.ai.guard import ai_ip_limiter, ai_limiter, response_dedup, usage_tracker

    saved = {name: getattr(settings, name) for name in ("AI_PROVIDER", "AI_API_KEY", "AI_DEDUP_TTL_SECONDS")}
    settings.AI_PROVIDER = "gemini"
    settings.AI_API_KEY = None
    settings.AI_DEDUP_TTL_SECONDS = 0
    for item in (ai_limiter, ai_ip_limiter, usage_tracker, response_dedup):
        item.clear()
    yield
    for name, value in saved.items():
        setattr(settings, name, value)
    for item in (ai_limiter, ai_ip_limiter, usage_tracker, response_dedup):
        item.clear()


def owner_engine():
    """Engine for the owner role of the test database (setup/clean-up only)."""
    global _OWNER_ENGINE
    if _OWNER_ENGINE is None:
        _OWNER_ENGINE = create_engine(_TEST_OWNER_DATABASE_URL, pool_pre_ping=True)
    return _OWNER_ENGINE


_OWNER_ENGINE = None


@pytest.fixture(scope="session")
def owner_db():
    return owner_engine()
