"""Read-only schema audit for a migrated database (integration & staging validation).

Run with the OWNER role (it reads catalogs only, changes nothing):

    DATABASE_URL=<owner url> python -m app.cli.schema_audit [--runtime-role bus_app]

Checks, against the code (``app.db.rls`` and the Alembic scripts):
  * the database is at the single Alembic head;
  * every table with ``organization_id`` is a tenant table in ``rls.TENANT_TABLES``
    and every tenant table exists, with ``organization_id`` NOT NULL and a foreign
    key to ``organizations``;
  * RLS is enabled and FORCED with the ``tenant_isolation`` policy built on
    ``app_current_org()`` (USING and WITH CHECK) on every tenant table and on
    ``organizations``;
  * every ``branch_id`` column references ``branches``;
  * the runtime group holds exactly the privileges of ``rls.grant_statements``
    (no TRUNCATE/REFERENCES/TRIGGER, nothing on ``alembic_version``), PUBLIC holds
    nothing on any table, and no runtime role owns a table;
  * optionally, the runtime LOGIN role is NOSUPERUSER, NOBYPASSRLS, a member of
    the group and owns nothing.
Foreign key columns without an index are reported as warnings (performance,
not correctness). Exit code 1 when any check fails.
"""
from __future__ import annotations

import argparse
import sys
from typing import Optional

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection

from app.core.config import settings
from app.db import rls

NON_TENANT_TABLES = {"organizations", "alembic_version"}
FULL_DML = {"SELECT", "INSERT", "UPDATE", "DELETE"}


def _alembic_heads() -> set[str]:
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "alembic"))
    return set(ScriptDirectory.from_config(config).get_heads())


def audit(conn: Connection, runtime_role: Optional[str] = None) -> tuple[list[str], list[str]]:
    problems: list[str] = []
    warnings: list[str] = []
    q = lambda sql, **p: conn.execute(text(sql), p).all()  # noqa: E731

    heads = _alembic_heads()
    current = {r[0] for r in q("SELECT version_num FROM alembic_version")}
    if current != heads:
        problems.append(f"alembic_version {sorted(current)} khác head {sorted(heads)}")

    tables = {r[0] for r in q(
        "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND c.relkind = 'r'")}
    with_org = {r[0]: r[1] for r in q(
        "SELECT table_name, is_nullable FROM information_schema.columns "
        "WHERE table_schema = 'public' AND column_name = 'organization_id'")}
    expected = set(rls.TENANT_TABLES)
    for t in sorted(set(with_org) - expected):
        problems.append(f"{t}: có organization_id nhưng không nằm trong rls.TENANT_TABLES")
    for t in sorted(expected - tables):
        problems.append(f"{t}: thiếu bảng tenant")
    for t in sorted(tables - expected - NON_TENANT_TABLES):
        problems.append(f"{t}: bảng không phải tenant và không có trong danh sách ngoại lệ")
    for t in sorted(expected & tables):
        if t not in with_org:
            problems.append(f"{t}: thiếu cột organization_id")
        elif with_org[t] != "NO":
            problems.append(f"{t}: organization_id cho phép NULL")

    fks = q(
        "SELECT cl.relname, a.attname, rc.relname, con.conkey, con.conrelid "
        "FROM pg_constraint con JOIN pg_class cl ON cl.oid = con.conrelid "
        "JOIN pg_class rc ON rc.oid = con.confrelid "
        "JOIN pg_namespace n ON n.oid = cl.relnamespace "
        "JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = ANY(con.conkey) "
        "WHERE con.contype = 'f' AND n.nspname = 'public'")
    fk_targets: dict[tuple[str, str], set[str]] = {}
    for table, column, target, _, _ in fks:
        fk_targets.setdefault((table, column), set()).add(target)
    for t in sorted(expected & tables):
        if "organizations" not in fk_targets.get((t, "organization_id"), set()):
            problems.append(f"{t}.organization_id: thiếu khoá ngoại tới organizations")
    for (t,) in q("SELECT table_name FROM information_schema.columns "
                  "WHERE table_schema = 'public' AND column_name = 'branch_id'"):
        if "branches" not in fk_targets.get((t, "branch_id"), set()):
            problems.append(f"{t}.branch_id: thiếu khoá ngoại tới branches")

    # FK lookups (ON DELETE checks, joins) not served by any index (warning only).
    # A composite tenant FK (x_id, organization_id) is served by an index that
    # starts with x_id; organization_id alone is too coarse to count.
    org_attnums = {r[0]: r[1] for r in q(
        "SELECT c.relname, a.attnum FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid "
        "JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND a.attname = 'organization_id'")}
    indexed = q(
        "SELECT cl.relname, i.indkey::int2[] FROM pg_index i JOIN pg_class cl ON cl.oid = i.indrelid "
        "JOIN pg_namespace n ON n.oid = cl.relnamespace WHERE n.nspname = 'public'")
    index_keys: dict[str, list[list[int]]] = {}
    for table, keys in indexed:
        index_keys.setdefault(table, []).append(list(keys))
    seen = set()
    for table, _, target, conkey, _ in fks:
        key = (table, tuple(conkey))
        if key in seen:
            continue
        seen.add(key)
        leading = set(conkey) - {org_attnums.get(table)} or set(conkey)
        if not any(k and k[0] in leading for k in index_keys.get(table, [])):
            cols = [r[0] for r in q(
                "SELECT attname FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid "
                "WHERE c.relname = :t AND a.attnum = ANY(:k) ORDER BY a.attnum", t=table, k=list(conkey))]
            warnings.append(f"{table}({', '.join(cols)}) -> {target}: khoá ngoại chưa có index")

    rls_rows = {r[0]: (r[1], r[2]) for r in q(
        "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity FROM pg_class c "
        "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND c.relkind = 'r'")}
    policies = {(r[0], r[1]): (r[2], r[3], r[4]) for r in q(
        "SELECT tablename, policyname, cmd, qual, with_check FROM pg_policies WHERE schemaname = 'public'")}
    for t in sorted((expected & tables) | {"organizations"}):
        enabled, forced = rls_rows.get(t, (False, False))
        if not (enabled and forced):
            problems.append(f"{t}: RLS enabled={enabled} force={forced}")
        policy = policies.get((t, rls.POLICY_NAME))
        if policy is None:
            problems.append(f"{t}: thiếu policy {rls.POLICY_NAME}")
            continue
        cmd, qual, check = policy
        column = "id" if t == "organizations" else "organization_id"
        for label, expr in (("USING", qual), ("WITH CHECK", check)):
            if not expr or "app_current_org()" not in expr or column not in expr:
                problems.append(f"{t}: policy {label} không dựa trên {column} = app_current_org(): {expr}")
        if cmd != "ALL":
            problems.append(f"{t}: policy áp cho {cmd}, không phải ALL")
    extra = sorted({t for (t, _) in policies} - expected - {"organizations"})
    for t in extra:
        warnings.append(f"{t}: có policy nhưng không phải bảng tenant")

    grants: dict[str, set[str]] = {}
    for table, privilege in q(
            "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
            "WHERE table_schema = 'public' AND grantee = :g", g=rls.RUNTIME_GROUP):
        grants.setdefault(table, set()).add(privilege)
    for t in sorted(expected & tables):
        want = {"SELECT", "INSERT"} if t in rls.APPEND_ONLY_TABLES else FULL_DML
        if grants.get(t, set()) != want:
            problems.append(f"{t}: quyền runtime {sorted(grants.get(t, set()))}, mong đợi {sorted(want)}")
    if grants.get("organizations", set()) != {"SELECT"}:
        problems.append(f"organizations: quyền bảng runtime {sorted(grants.get('organizations', set()))}, mong đợi SELECT")
    org_columns = {r[0] for r in q(
        "SELECT column_name FROM information_schema.column_privileges WHERE table_schema = 'public' "
        "AND table_name = 'organizations' AND grantee = :g AND privilege_type = 'UPDATE'", g=rls.RUNTIME_GROUP)}
    if org_columns != set(rls.ORGANIZATION_UPDATE_COLUMNS):
        problems.append(f"organizations: cột UPDATE {sorted(org_columns)}, mong đợi {sorted(rls.ORGANIZATION_UPDATE_COLUMNS)}")
    if grants.get("alembic_version"):
        problems.append(f"alembic_version: runtime có quyền {sorted(grants['alembic_version'])}")
    for t in sorted(set(grants) - expected - {"organizations"}):
        problems.append(f"{t}: runtime có quyền ngoài danh sách")
    public = q("SELECT table_name, privilege_type FROM information_schema.role_table_grants "
               "WHERE table_schema = 'public' AND grantee = 'PUBLIC'")
    for table, privilege in public:
        problems.append(f"{table}: PUBLIC có quyền {privilege}")

    runtime_owned = q(
        "SELECT c.relname, r.rolname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "JOIN pg_roles r ON r.oid = c.relowner WHERE n.nspname = 'public' AND c.relkind IN ('r','v','S') "
        "AND (r.rolname = :g OR pg_has_role(r.oid, :g, 'MEMBER') AND NOT r.rolsuper)", g=rls.RUNTIME_GROUP)
    for table, owner in runtime_owned:
        problems.append(f"{table}: thuộc sở hữu của role runtime {owner}")

    if runtime_role:
        role = conn.execute(text(
            "SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolcanlogin, "
            "pg_has_role(oid, :g, 'MEMBER') FROM pg_roles WHERE rolname = :n"),
            {"n": runtime_role, "g": rls.RUNTIME_GROUP}).first()
        if role is None:
            problems.append(f"không có role {runtime_role}")
        elif role[0] or role[1] or role[2] or role[3] or not role[4] or not role[5]:
            problems.append(f"role {runtime_role}: super={role[0]} bypassrls={role[1]} createrole={role[2]} "
                            f"createdb={role[3]} login={role[4]} member={role[5]}")
    return problems, warnings


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runtime-role", help="tên role đăng nhập của backend (ví dụ bus_app)")
    args = parser.parse_args(argv)
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    engine = create_engine(settings.DATABASE_URL)
    try:
        with engine.connect() as conn:
            problems, warnings = audit(conn, args.runtime_role)
    finally:
        engine.dispose()
    for w in warnings:
        print(f"WARN {w}")
    for p in problems:
        print(f"FAIL {p}")
    print(f"schema audit: {len(problems)} lỗi, {len(warnings)} cảnh báo")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
