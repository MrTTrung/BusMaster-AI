"""Database roles for Row-Level Security (enterprise Q-01). Owner-only tool.

Run with the OWNER/migration credentials (the Docker "migrate" service), never
from the running backend:

    python -m app.cli.db_roles ensure-runtime-login --name bus_app
        Creates or updates the LOGIN role the backend uses: member of
        bus_app_runtime, NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE.
        Password: environment variable APP_DB_PASSWORD, else one line on stdin.
        It is never accepted as an argument and never printed.
    python -m app.cli.db_roles apply-grants
        Re-applies RLS policies and runtime grants (after a restore made with
        --no-privileges, the scripts/db-restore.ps1 default).
    python -m app.cli.db_roles verify [--name bus_app]
        Prints RLS state per table and the runtime role's attributes; exit 1
        when something is missing.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from typing import Optional

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.db import rls

ROLE_NAME = re.compile(r"^[a-z_][a-z0-9_]{2,62}$")
MIN_PASSWORD = 16


class RoleError(ValueError):
    pass


def _require_owner(conn: Connection) -> None:
    allowed = conn.execute(text(
        "SELECT rolsuper OR rolcreaterole FROM pg_roles WHERE rolname = current_user")).scalar()
    if not allowed:
        raise RoleError("cần quyền owner/superuser (chạy bằng dịch vụ migrate)")


def ensure_runtime_login(conn: Connection, name: str, password: str) -> str:
    if not ROLE_NAME.match(name or "") or name == rls.RUNTIME_GROUP:
        raise RoleError("tên role chỉ gồm a-z, 0-9, _ (3-63 ký tự) và khác bus_app_runtime")
    if not password or len(password) < MIN_PASSWORD:
        raise RoleError(f"mật khẩu phải có ít nhất {MIN_PASSWORD} ký tự")
    _require_owner(conn)
    from psycopg import sql

    raw = conn.connection.dbapi_connection
    exists = conn.execute(text("SELECT 1 FROM pg_roles WHERE rolname = :n"), {"n": name}).scalar()
    verb = "ALTER" if exists else "CREATE"
    statement = sql.SQL(
        "{verb} ROLE {name} LOGIN PASSWORD {pw} NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION INHERIT"
    ).format(verb=sql.SQL(verb), name=sql.Identifier(name), pw=sql.Literal(password))
    with raw.cursor() as cur:  # composed with psycopg quoting; not logged
        cur.execute(statement)
        cur.execute(sql.SQL("GRANT {group} TO {name}").format(
            group=sql.Identifier(rls.RUNTIME_GROUP), name=sql.Identifier(name)))
    owned = conn.execute(text(
        "SELECT count(*) FROM pg_class WHERE relowner = (SELECT oid FROM pg_roles WHERE rolname = :n)"),
        {"n": name}).scalar()
    if owned:
        raise RoleError(f"role {name} sở hữu {owned} đối tượng; role runtime không được sở hữu bảng")
    return "updated" if exists else "created"


def apply_grants(conn: Connection) -> None:
    _require_owner(conn)
    for statement in rls.install_statements():
        conn.execute(text(statement))


def verify(conn: Connection, name: Optional[str]) -> list[str]:
    problems = []
    rows = conn.execute(text(
        "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity, "
        "(SELECT count(*) FROM pg_policies p WHERE p.schemaname = 'public' AND p.tablename = c.relname) "
        "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relname <> 'alembic_version' ORDER BY 1")).all()
    for table, enabled, forced, policies in rows:
        print(f"{table:22} rls={enabled} force={forced} policies={policies}")
        if not (enabled and forced and policies):
            problems.append(f"{table}: RLS chưa đầy đủ")
    if name:
        role = conn.execute(text(
            "SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolcanlogin, "
            "pg_has_role(oid, :g, 'USAGE') FROM pg_roles WHERE rolname = :n"),
            {"n": name, "g": rls.RUNTIME_GROUP}).first()
        if role is None:
            problems.append(f"không có role {name}")
        else:
            print(f"role {name}: super={role[0]} bypassrls={role[1]} createrole={role[2]} "
                  f"createdb={role[3]} login={role[4]} member_of_{rls.RUNTIME_GROUP}={role[5]}")
            if role[0] or role[1] or role[2] or role[3] or not role[4] or not role[5]:
                problems.append(f"role {name} không đúng quyền tối thiểu")
    return problems


def main(argv: Optional[list[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Vietnamese text on a non-UTF-8 console
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Role database cho Row-Level Security (chỉ owner).")
    sub = parser.add_subparsers(dest="command", required=True)
    login = sub.add_parser("ensure-runtime-login")
    login.add_argument("--name", required=True)
    sub.add_parser("apply-grants")
    check = sub.add_parser("verify")
    check.add_argument("--name")
    args, unknown = parser.parse_known_args(argv)
    if unknown:  # never echo unknown arguments: one could be a password
        print("Tham số không hợp lệ.", file=sys.stderr)
        return 2

    from app.db.session import engine  # credentials from the environment

    try:
        if args.command == "ensure-runtime-login":
            password = os.environ.get("APP_DB_PASSWORD") or sys.stdin.readline().rstrip("\r\n")
            with engine.begin() as conn:
                result = ensure_runtime_login(conn, args.name, password)
            print(f"Role {args.name}: {result}.")
        elif args.command == "apply-grants":
            with engine.begin() as conn:
                apply_grants(conn)
            print("Đã áp dụng lại policy và quyền RLS.")
        else:
            with engine.connect() as conn:
                problems = verify(conn, args.name)
            for p in problems:
                print(f"LỖI: {p}", file=sys.stderr)
            return 1 if problems else 0
    except RoleError as exc:
        print(f"Không thực hiện được: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
