"""The migrated test database matches the code (app.cli.schema_audit).

Runs the read-only audit through the owner role against the same database the
suite uses: single Alembic head, every organization_id table is a tenant table
with NOT NULL + FK, FORCE RLS with the tenant policy, exact runtime grants and a
runtime login role that is not privileged.
"""
from sqlalchemy.engine import make_url

from app.cli import schema_audit
from app.core.config import settings


def test_schema_matches_the_code(owner_db):
    runtime_role = make_url(settings.DATABASE_URL).username
    with owner_db.connect() as conn:
        problems, _warnings = schema_audit.audit(conn, runtime_role)
    assert problems == []


def test_audit_reports_a_weakened_table(owner_db):
    """The audit is not a rubber stamp: dropping FORCE on one table is reported."""
    with owner_db.connect() as conn:
        tx = conn.begin()
        try:
            conn.exec_driver_sql("ALTER TABLE public.vehicle_costs NO FORCE ROW LEVEL SECURITY")
            conn.exec_driver_sql("GRANT TRUNCATE ON public.stops TO bus_app_runtime")
            problems, _ = schema_audit.audit(conn)
        finally:
            tx.rollback()
    assert any(p.startswith("vehicle_costs: RLS") for p in problems)
    assert any(p.startswith("stops: quyền runtime") for p in problems)
