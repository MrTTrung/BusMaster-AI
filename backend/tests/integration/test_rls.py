"""PostgreSQL Row-Level Security, tested at the database (enterprise Q-01, layer 2).

Everything here uses raw SQL on the application's engine, which connects as
the runtime role (the conftest refuses superusers, BYPASSRLS and table
owners). The ORM tenant filter is not involved, so these tests show what the
database alone enforces. Setup and clean-up use the owner role.
"""

import threading
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError

from app.core.security import create_access_token
from app.core.tenancy import ORG_KEY, TenantContextError, clear_organization, set_organization
from app.db import rls
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.db.tenant import TenantScoped
from app.main import app

client = TestClient(app)
SET = text("SELECT set_config('app.organization_id', :o, true)")


def _plate() -> str:
    return f"RL{uuid.uuid4().hex[:8].upper()}"


@pytest.fixture
def orgs(owner_db):
    """Default organization A and a new organization B, one vehicle each."""
    with SessionLocal() as db:
        org_a = db.info[ORG_KEY]
    org_b = uuid.uuid4()
    va, vb = uuid.uuid4(), uuid.uuid4()
    with owner_db.begin() as o:
        o.execute(text("INSERT INTO organizations (id, code, name) VALUES (:i, :c, 'Pytest RLS B')"),
                  {"i": org_b, "c": f"pytest-rls-{uuid.uuid4().hex[:6]}"})
        for vid, org in ((va, org_a), (vb, org_b)):
            o.execute(text("INSERT INTO vehicles (id, organization_id, license_plate, vehicle_type, seat_capacity, "
                           "status, is_active) VALUES (:i, :o, :p, 'Coach', 29, 'AVAILABLE', true)"),
                      {"i": vid, "o": org, "p": _plate()})
    yield {"a": org_a, "b": org_b, "va": va, "vb": vb}
    with owner_db.begin() as o:
        o.execute(text("DELETE FROM audit_logs WHERE organization_id = :b"), {"b": org_b})
        o.execute(text("DELETE FROM users WHERE organization_id = :b"), {"b": org_b})
        o.execute(text("DELETE FROM vehicles WHERE id IN (:a, :b) OR organization_id = :ob"),
                  {"a": va, "b": vb, "ob": org_b})
        o.execute(text("DELETE FROM organizations WHERE id = :b"), {"b": org_b})


def _visible(conn, ids):
    return {r[0] for r in conn.execute(text("SELECT id FROM vehicles WHERE id = ANY(:ids)"), {"ids": list(ids)})}


# 1, 2 -------------------------------------------------------------------------
def test_each_organization_reads_only_its_own_rows(orgs):
    for me, mine, other in (("a", "va", "b"), ("b", "vb", "a")):
        with engine.begin() as conn:
            conn.execute(SET, {"o": str(orgs[me])})
            assert _visible(conn, [orgs["va"], orgs["vb"]]) == {orgs[mine]}
            count = conn.execute(text("SELECT count(*) FROM vehicles WHERE organization_id = :x"),
                                 {"x": orgs[other]}).scalar()
            assert count == 0


# 3 ----------------------------------------------------------------------------
def test_cannot_insert_a_row_for_another_organization(orgs):
    with engine.connect() as conn:
        conn.begin()
        conn.execute(SET, {"o": str(orgs["a"])})
        with pytest.raises(ProgrammingError, match="row-level security"):
            conn.execute(text("INSERT INTO vehicles (id, organization_id, license_plate, vehicle_type, seat_capacity, "
                              "status, is_active) VALUES (:i, :o, :p, 'Coach', 29, 'AVAILABLE', true)"),
                         {"i": uuid.uuid4(), "o": orgs["b"], "p": _plate()})
        conn.rollback()


# 4, 5 -------------------------------------------------------------------------
def test_cannot_update_or_delete_another_organizations_rows(orgs, owner_db):
    with engine.begin() as conn:
        conn.execute(SET, {"o": str(orgs["a"])})
        assert conn.execute(text("UPDATE vehicles SET brand = 'hijack' WHERE id = :b"), {"b": orgs["vb"]}).rowcount == 0
        assert conn.execute(text("DELETE FROM vehicles WHERE id = :b"), {"b": orgs["vb"]}).rowcount == 0
    with engine.connect() as conn:
        conn.begin()
        conn.execute(SET, {"o": str(orgs["a"])})
        with pytest.raises(ProgrammingError, match="row-level security"):  # moving own row to B
            conn.execute(text("UPDATE vehicles SET organization_id = :b WHERE id = :a"),
                         {"a": orgs["va"], "b": orgs["b"]})
        conn.rollback()
    with owner_db.connect() as o:
        row = o.execute(text("SELECT brand, organization_id FROM vehicles WHERE id = :b"), {"b": orgs["vb"]}).one()
        assert row.brand is None and row.organization_id == orgs["b"]
        assert o.execute(text("SELECT organization_id FROM vehicles WHERE id = :a"), {"a": orgs["va"]}).scalar() == orgs["a"]


# 6 ----------------------------------------------------------------------------
@pytest.mark.parametrize("value", [None, ""])
def test_missing_context_is_refused_not_empty(orgs, value):
    with engine.connect() as conn:
        conn.begin()
        if value is not None:
            conn.execute(SET, {"o": value})
        with pytest.raises(ProgrammingError, match="tenant context is not set"):
            conn.execute(text("SELECT id FROM vehicles WHERE id = :a"), {"a": orgs["va"]}).all()
        conn.rollback()


def test_malformed_context_is_refused(orgs):
    with engine.connect() as conn:
        conn.begin()
        conn.execute(SET, {"o": "' OR 1=1 --"})
        with pytest.raises(DBAPIError):
            conn.execute(text("SELECT id FROM vehicles")).all()
        conn.rollback()


# 7, 8 -------------------------------------------------------------------------
def test_context_ends_with_the_transaction(orgs):
    with engine.connect() as conn:
        with conn.begin():
            conn.execute(SET, {"o": str(orgs["a"])})
            assert _visible(conn, [orgs["va"]]) == {orgs["va"]}
        assert conn.execute(text("SELECT current_setting('app.organization_id', true)")).scalar() in (None, "")
        conn.rollback()
        with conn.begin():
            conn.execute(SET, {"o": str(orgs["b"])})
        with pytest.raises(ProgrammingError):  # after an aborted/finished one too
            conn.execute(text("SELECT id FROM vehicles")).all()
        conn.rollback()


def test_pooled_connections_do_not_inherit_a_previous_request(orgs, owner_db):
    with owner_db.begin() as o:
        uid = uuid.uuid4()
        o.execute(text("INSERT INTO users (id, organization_id, full_name, email, password_hash, role, is_active) "
                       "VALUES (:i, :o, 'Pytest RLS Admin B', :e, 'x', 'ADMIN', true)"),
                  {"i": uid, "o": orgs["b"], "e": f"rls.{uuid.uuid4().hex[:8]}@pytest-rls.example.com"})
    headers = {"Authorization": f"Bearer {create_access_token(uid, 'ADMIN')}"}
    for _ in range(3):
        assert client.get("/api/v1/vehicles/", headers=headers).status_code == 200
        # Check out more connections than the pool keeps, so the request's one is among them.
        conns = [engine.connect() for _ in range(engine.pool.size() + 2)]
        try:
            for conn in conns:
                assert conn.execute(text("SELECT current_setting('app.organization_id', true)")).scalar() in (None, "")
        finally:
            for conn in conns:
                conn.rollback()
                conn.close()


def test_sessions_on_parallel_threads_keep_their_own_organization(orgs):
    seen, errors = {}, []

    def work(name):
        try:
            with SessionLocal() as db:
                clear_organization(db)
                set_organization(db, orgs[name])
                for _ in range(20):
                    seen.setdefault(name, set()).update(
                        r[0] for r in db.execute(text("SELECT id FROM vehicles WHERE id = ANY(:ids)"),
                                                 {"ids": [orgs["va"], orgs["vb"]]}))
                    db.commit()
        except Exception as exc:  # pragma: no cover - reported below
            errors.append(exc)

    threads = [threading.Thread(target=work, args=(n,)) for n in ("a", "b")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert seen == {"a": {orgs["va"]}, "b": {orgs["vb"]}}


# 9 ----------------------------------------------------------------------------
@pytest.mark.parametrize("statement", [
    "SET row_security = off",  # followed by a read below
    "ALTER TABLE vehicles DISABLE ROW LEVEL SECURITY",
    "ALTER TABLE vehicles NO FORCE ROW LEVEL SECURITY",
    "DROP POLICY tenant_isolation ON vehicles",
    "CREATE POLICY open ON vehicles FOR SELECT USING (true)",
    "TRUNCATE vehicles",
    "ALTER ROLE CURRENT_USER BYPASSRLS",
    "CREATE TABLE public.pytest_rls_probe (id int)",
    "DELETE FROM audit_logs",
    "UPDATE audit_logs SET action = 'x'",
    "UPDATE organizations SET code = 'x'",
    "INSERT INTO organizations (id, code, name) VALUES (gen_random_uuid(), 'x', 'x')",
    "SELECT * FROM alembic_version",
    "GRANT bus_app_runtime TO CURRENT_USER",
])
def test_runtime_role_cannot_bypass_or_weaken_rls(orgs, statement):
    with engine.connect() as conn:
        conn.begin()
        conn.execute(SET, {"o": str(orgs["a"])})
        with pytest.raises(DBAPIError):
            conn.execute(text(statement))
            if statement.startswith("SET row_security"):
                conn.execute(text("SELECT id FROM vehicles")).all()
        conn.rollback()


def test_runtime_role_cannot_become_the_owner(owner_db):
    with owner_db.connect() as o:
        owner = o.execute(text("SELECT tableowner FROM pg_tables WHERE tablename = 'vehicles'")).scalar()
    with engine.connect() as conn:
        conn.begin()
        with pytest.raises(DBAPIError):
            conn.execute(text(f'SET ROLE "{owner}"'))
        conn.rollback()


def test_runtime_role_attributes():
    with engine.connect() as conn:
        row = conn.execute(text(
            "SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolreplication, "
            "pg_has_role(current_user, 'bus_app_runtime', 'USAGE') FROM pg_roles WHERE rolname = current_user")).one()
    assert tuple(row) == (False, False, False, False, False, True)


def test_documented_limit_sql_as_the_runtime_role_can_choose_its_context(orgs):
    """Not a protection RLS gives: SQL executed as the runtime role (e.g. an
    injection) can call set_config itself. End users never send SQL and the
    application only binds the account's organization; see app/db/rls.py."""
    with engine.begin() as conn:
        conn.execute(SET, {"o": str(orgs["b"])})
        assert _visible(conn, [orgs["vb"]]) == {orgs["vb"]}


# 10 ---------------------------------------------------------------------------
def test_every_tenant_table_has_forced_rls_and_one_policy(owner_db):
    metadata_tables = {m.local_table.name for m in Base.registry.mappers if issubclass(m.class_, TenantScoped)}
    assert set(rls.TENANT_TABLES) == metadata_tables
    with owner_db.connect() as o:
        rows = o.execute(text(
            "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity, "
            "(SELECT count(*) FROM pg_policies p WHERE p.tablename = c.relname AND p.schemaname = 'public') "
            "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relname <> 'alembic_version'")).all()
    state = {r[0]: tuple(r[1:]) for r in rows}
    assert set(state) == metadata_tables | {"organizations"}, "a table without RLS"
    assert all(v == (True, True, 1) for v in state.values()), state


def _migration(prefix: str):
    import importlib.util
    import pathlib

    path = next(pathlib.Path(__file__).resolve().parents[2].glob(f"alembic/versions/{prefix}_*.py"))
    spec = importlib.util.spec_from_file_location(f"migration_{prefix}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_migration_and_module_agree():
    """Each migration freezes the tables it covers; together they are rls.TENANT_TABLES."""
    core, shared, live = _migration("f2b3c4d5e6a7"), _migration("b5c7d9e1f3a5"), _migration("c9d1e3f5a7b9")
    docs, profiles = _migration("d1e3f5a7b9c1"), _migration("e3f5a7b9c1d3")
    reviews, blog, costs = _migration("f5a7b9c1d3e5"), _migration("a7b9c1d3e5f7"), _migration("b9c1d3e5f7a9")
    social, guest = _migration("b2d4f6a8c0e2"), _migration("c4e6a8b0d2f4")
    assert tuple(core.TABLES) == rls.CORE_TENANT_TABLES
    assert set(core.FUNCTIONS) == set(rls.LOOKUP_FUNCTIONS)
    assert tuple(shared.RLS_TABLES) == rls.SHARED_RIDE_TABLES
    assert tuple(live.RLS_TABLES) == rls.LIVE_TRIP_TABLES
    assert tuple(docs.RLS_TABLES) == rls.FLEET_DOCUMENT_TABLES
    assert tuple(profiles.RLS_TABLES) == rls.PROFILE_TABLES
    assert tuple(reviews.RLS_TABLES) == rls.REVIEW_TABLES
    assert tuple(blog.RLS_TABLES) == rls.BLOG_TABLES
    assert tuple(costs.RLS_TABLES) == rls.VEHICLE_COST_TABLES
    assert tuple(social.RLS_TABLES) == rls.SOCIAL_TABLES
    assert tuple(guest.RLS_TABLES) == rls.GUEST_BOOKING_TABLES
    assert rls.TENANT_TABLES == (rls.CORE_TENANT_TABLES + rls.SHARED_RIDE_TABLES + rls.LIVE_TRIP_TABLES
                                 + rls.FLEET_DOCUMENT_TABLES + rls.PROFILE_TABLES + rls.REVIEW_TABLES
                                 + rls.BLOG_TABLES + rls.VEHICLE_COST_TABLES + rls.SOCIAL_TABLES
                                 + rls.GUEST_BOOKING_TABLES)


def test_owner_role_is_a_superuser_and_bypasses_rls_by_design(orgs, owner_db):
    """The owner/migration role must never be the backend's role: it sees all."""
    with owner_db.connect() as o:
        assert o.execute(text("SELECT rolsuper FROM pg_roles WHERE rolname = current_user")).scalar() is True
        assert len(_visible(o, [orgs["va"], orgs["vb"]])) == 2


def test_definer_functions_are_narrow(owner_db):
    with owner_db.connect() as o:
        rows = o.execute(text(
            "SELECT p.proname, p.prosecdef, p.proconfig, has_function_privilege('public', p.oid, 'EXECUTE') "
            "FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'public' AND p.proname LIKE 'app_org_for_%'")).all()
    assert {r[0] for r in rows} == {"app_org_for_email", "app_org_for_user", "app_org_for_code"}
    for name, definer, config, public_exec in rows:
        assert definer and not public_exec, name
        assert any(c.startswith("search_path=") for c in config or []), name


# 11 ---------------------------------------------------------------------------
def test_a_job_session_without_organization_reads_nothing(orgs):
    """No background job uses the database today; any future one must bind an
    organization. Without it both layers refuse."""
    with SessionLocal() as db:
        clear_organization(db)
        from app.models.vehicle import Vehicle

        with pytest.raises(TenantContextError):
            db.query(Vehicle).all()
        with pytest.raises(ProgrammingError, match="tenant context"):
            db.execute(text("SELECT id FROM vehicles")).all()
        db.rollback()
        set_organization(db, orgs["b"])
        assert {v.id for v in db.query(Vehicle).filter(Vehicle.id.in_([orgs["va"], orgs["vb"]]))} == {orgs["vb"]}


# 12 ---------------------------------------------------------------------------
def test_public_access_exposes_no_business_data(orgs):
    for path in ("/api/v1/vehicles/", "/api/v1/users", "/api/v1/branches", "/api/v1/organizations/current",
                 "/api/v1/bookings", "/api/v1/customers", "/api/v1/audit-logs"):
        assert client.get(path).status_code == 401, path
    with engine.connect() as conn:
        # Without context the runtime role cannot even list organizations.
        conn.begin()
        with pytest.raises(ProgrammingError):
            conn.execute(text("SELECT code FROM organizations")).all()
        conn.rollback()
        # The public lookup gives an id for an active code only.
        assert conn.execute(text("SELECT app_org_for_code('default')")).scalar() == orgs["a"]
        assert conn.execute(text("SELECT app_org_for_code('no-such-code')")).scalar() is None
        conn.rollback()


# Context setting and cross-organization uniqueness -----------------------------
def test_only_the_tenancy_module_sets_the_database_context():
    import pathlib

    root = pathlib.Path(__file__).resolve().parents[2] / "app"
    hits = sorted(str(p.relative_to(root)).replace("\\", "/") for p in root.rglob("*.py")
                  if "set_config(" in p.read_text(encoding="utf-8").replace("``set_config(", ""))
    assert hits == ["core/tenancy.py"]  # rls.py only names it in its docstring


def _admin_b(owner_db, orgs):
    from app.core.security import hash_password

    uid = uuid.uuid4()
    with owner_db.begin() as o:
        o.execute(text("INSERT INTO users (id, organization_id, full_name, email, password_hash, role, is_active) "
                       "VALUES (:i, :o, 'Pytest RLS Admin B', :e, :h, 'ADMIN', true)"),
                  {"i": uid, "o": orgs["b"], "e": f"rls.b.{uuid.uuid4().hex[:8]}@pytest-rls.example.com",
                   "h": hash_password("Pytest-Rls-Passw0rd", rounds=4)})
        email = o.execute(text("SELECT email FROM users WHERE id = :i"), {"i": uid}).scalar()
    return uid, email


def test_an_email_used_in_another_organization_is_a_conflict_not_an_error(orgs, owner_db):
    _, taken = _admin_b(owner_db, orgs)
    response = client.post("/api/v1/auth/register", json={
        "full_name": "Pytest Rls Register", "email": taken, "phone": f"09{uuid.uuid4().int % 10**8:08d}",
        "password": "Pytest-Rls-Passw0rd"})
    assert response.status_code == 409, response.text
    assert orgs["b"].hex not in response.text and str(orgs["b"]) not in response.text


def test_admin_cannot_create_a_user_whose_email_exists_in_another_organization(orgs, owner_db):
    """The admin acts in organization B; the email belongs to organization A."""
    admin_b, _ = _admin_b(owner_db, orgs)
    taken = f"rls.a.{uuid.uuid4().hex[:8]}@pytest-rls.example.com"
    with owner_db.begin() as o:
        o.execute(text("INSERT INTO users (id, organization_id, full_name, email, password_hash, role, is_active) "
                       "VALUES (gen_random_uuid(), :o, 'Pytest RLS A', :e, 'x', 'STAFF', true)"),
                  {"o": orgs["a"], "e": taken})
    headers = {"Authorization": f"Bearer {create_access_token(admin_b, 'ADMIN')}"}
    try:
        response = client.post("/api/v1/users", headers=headers, json={
            "full_name": "Pytest Rls Dup", "email": taken, "role": "STAFF", "password": "Pytest-Rls-Passw0rd"})
        assert response.status_code == 409, response.text
    finally:
        with owner_db.begin() as o:
            o.execute(text("DELETE FROM audit_logs WHERE target_id IN (SELECT id::text FROM users WHERE email = :e)"),
                      {"e": taken})
            o.execute(text("DELETE FROM users WHERE email = :e"), {"e": taken})
