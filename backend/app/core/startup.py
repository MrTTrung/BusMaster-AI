"""Database readiness and audit-trail initialisation at start-up (TASK 27).

Before TASK 27 the start-up hook returned silently when the database could not
be reached, leaving the audit trail (D-16) switched off for the life of the
process, even in production. Now:

- production: the database is tried up to ``attempts`` times, ``delay`` seconds
  apart. If it never answers, or the audit trail cannot be initialised for any
  reason, start-up fails with a clear error (Uvicorn exits; the container's
  restart policy starts it again). The application never serves requests in
  production without the audit trail.
- development / test: one attempt, as before. A missing database or audit
  table only logs a warning and audit writing stays off, so a local server
  still starts against a database that is not migrated yet.

Log lines name the exception type only: driver messages can carry host, user
or database names, and never belong in logs next to a connection string.
"""

from __future__ import annotations

import logging
import time
from typing import Callable

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.services import audit

logger = logging.getLogger("app.startup")


class StartupError(RuntimeError):
    """The application must not start (production safety requirement)."""


def _is_production(app_env: str) -> bool:
    return (app_env or "").strip().lower() == "production"


def wait_for_database(
    engine: Engine,
    attempts: int,
    delay: float,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """True as soon as ``SELECT 1`` succeeds; False after ``attempts`` failures."""
    attempts = max(1, int(attempts))
    for attempt in range(1, attempts + 1):
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            if attempt > 1:
                logger.info("database reachable after %d attempts", attempt)
            return True
        except Exception as exc:  # any driver/network error means "not ready yet"
            logger.warning(
                "database not reachable (attempt %d/%d): %s", attempt, attempts, type(exc).__name__
            )
            if attempt < attempts:
                sleep(delay)
    return False


def initialize_audit(
    engine: Engine,
    app_env: str,
    *,
    attempts: int,
    delay: float,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """Wait for the database, then switch the audit trail on.

    Returns whether auditing is enabled. In production it either returns True
    or raises StartupError.
    """
    production = _is_production(app_env)
    if not wait_for_database(engine, attempts if production else 1, delay, sleep):
        if production:
            raise StartupError(
                f"database unreachable after {max(1, int(attempts))} attempts: "
                "refusing to start without the audit trail"
            )
        logger.warning("database unreachable at start-up; audit logging is disabled until restart")
        audit.set_enabled(False)
        return False
    try:
        return audit.configure_audit(engine, app_env)
    except Exception as exc:
        if production:
            raise StartupError(
                f"audit trail could not be initialised ({type(exc).__name__}): refusing to start"
            ) from exc
        logger.warning(
            "audit trail could not be initialised (%s); audit logging is disabled", type(exc).__name__
        )
        audit.set_enabled(False)
        return False


# ---------------------------------------------------------------------------
# Row-Level Security (enterprise Q-01, layer 2)
# ---------------------------------------------------------------------------
_ROLE_CHECK = text(
    """
    SELECT r.rolsuper, r.rolbypassrls,
           EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                   WHERE n.nspname = 'public' AND pg_has_role(c.relowner, 'USAGE')) AS owns_tables,
           (SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relname = ANY(:tables)
              AND c.relrowsecurity AND c.relforcerowsecurity) AS forced_tables
    FROM pg_roles r WHERE r.rolname = current_user
    """
)


def database_role_problems(engine: Engine) -> list[str]:
    """Why the connected role would not be held by RLS; empty when it is."""
    from app.db import rls

    tables = list(rls.TENANT_TABLES) + ["organizations"]
    with engine.connect() as connection:
        row = connection.execute(_ROLE_CHECK, {"tables": tables}).one()
    problems = []
    if row.rolsuper:
        problems.append("role is a superuser")
    if row.rolbypassrls:
        problems.append("role has BYPASSRLS")
    if row.owns_tables:
        problems.append("role owns application tables")
    if row.forced_tables != len(tables):
        problems.append(f"row-level security forced on {row.forced_tables}/{len(tables)} tables")
    return problems


def missing_schema(engine: Engine) -> list[str]:
    """Tables and columns this version of the code needs and the database lacks.

    Read from the PostgreSQL catalog, not from alembic_version: the runtime role
    may read the catalog but has no right on alembic_version.
    """
    from app.db.base import Base

    with engine.connect() as connection:
        found: dict[str, set[str]] = {}
        for table, column in connection.execute(text(
            "SELECT c.relname, a.attname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped "
            "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')")):
            found.setdefault(table, set()).add(column)
    missing = []
    for table in Base.metadata.sorted_tables:
        if table.name not in found:
            missing.append(table.name)
        else:
            missing += [f"{table.name}.{c.name}" for c in table.columns if c.name not in found[table.name]]
    return missing


def check_schema(engine: Engine, app_env: str) -> bool:
    """Code newer than the database: production refuses to serve, development logs an error.

    Without this a missing migration only showed up as an unexplained HTTP 500 on
    the first request that touched a new table (/admin/social, 2026-12-26).
    """
    try:
        missing = missing_schema(engine)
    except Exception as exc:
        missing = [f"check failed ({type(exc).__name__})"]
    if not missing:
        return True
    message = "database is behind this version of the code; run the Alembic migrations. Missing: " + ", ".join(missing)
    if _is_production(app_env):
        raise StartupError(message + ": refusing to start")
    logger.error(message)
    return False


def check_database_role(engine: Engine, app_env: str) -> bool:
    """Production refuses to serve as a role that RLS does not hold.

    The backend must connect as the runtime login role (app.cli.db_roles,
    docs/deployment/DATABASE_ROLES_RLS.md), never as the owner/migration role.
    Development only warns: a local database may predate the RLS migration.
    """
    try:
        problems = database_role_problems(engine)
    except Exception as exc:
        problems = [f"role check failed ({type(exc).__name__})"]
    if not problems:
        return True
    message = "database role is not restricted by row-level security: " + "; ".join(problems)
    if _is_production(app_env):
        raise StartupError(message + ": refusing to start")
    logger.warning(message)
    return False
