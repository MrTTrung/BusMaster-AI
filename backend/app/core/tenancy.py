"""Organization (tenant) isolation for every ORM session (enterprise Q-01).

Fail-closed rules, enforced on ``sqlalchemy.orm.Session`` events:

* Reads, ORM updates and ORM deletes that touch a tenant table are filtered by
  the session's organization (``with_loader_criteria``, also applied to lazy
  relationship loads). With no organization in the session, such a statement
  raises ``TenantContextError`` instead of returning everyone's rows.
* New tenant rows get the session's organization. A row stamped with another
  organization, or a change of ``organization_id`` on an existing row, raises.
* ``system_scope`` disables the filter for the few lookups that must happen
  before the organization is known (login by e-mail, token user lookup). New
  rows written under it must carry an explicit ``organization_id``.

The organization comes from the authenticated user (``api.deps.auth``) or, for
public endpoints, from ``settings.PUBLIC_ORGANIZATION_CODE`` - never from the
request body or headers.

Second layer (PostgreSQL Row-Level Security, app/db/rls.py): at the start of
every transaction, and when the organization is set inside one, the session
runs ``set_config('app.organization_id', <uuid>, true)``. The setting is
transaction-local: it is gone at COMMIT/ROLLBACK, so a pooled connection never
carries it to the next request. The value is a bound parameter. Lookups that
must happen before the organization is known go through the SECURITY DEFINER
functions ``app_org_for_email/user/code``; ``system_scope`` only switches off
the ORM filter and does not bypass RLS for the runtime role.
"""

from __future__ import annotations

import uuid
from contextlib import contextmanager
from typing import Iterator, Optional

from sqlalchemy import event, inspect, text
from sqlalchemy.orm import ORMExecuteState, Session, with_loader_criteria

from app.db.tenant import TenantScoped

ORG_KEY = "tenant_organization_id"
SYSTEM_KEY = "tenant_system_scope"


class TenantContextError(RuntimeError):
    """A tenant table was used without an organization context."""


_SET_CONTEXT = text("SELECT set_config('app.organization_id', :organization_id, true)")


def _apply_database_context(connection, organization_id: Optional[uuid.UUID]) -> None:
    connection.execute(_SET_CONTEXT, {"organization_id": str(organization_id) if organization_id else ""})


def set_organization(session: Session, organization_id: uuid.UUID) -> None:
    if not isinstance(organization_id, uuid.UUID):
        raise TenantContextError("organization id must be a UUID")
    current = session.info.get(ORG_KEY)
    if current is not None and current != organization_id:
        raise TenantContextError("the session already belongs to another organization")
    session.info[ORG_KEY] = organization_id
    if session.in_transaction():
        # The transaction began before the organization was known (lookup of
        # the account); give the database the context now.
        _apply_database_context(session.connection(), organization_id)


def clear_organization(session: Session) -> None:
    had = session.info.pop(ORG_KEY, None)
    session.info.pop(SYSTEM_KEY, None)
    if had is not None and session.in_transaction():
        _apply_database_context(session.connection(), None)


def current_organization(session: Session) -> Optional[uuid.UUID]:
    return session.info.get(ORG_KEY)


@contextmanager
def system_scope(session: Session) -> Iterator[Session]:
    previous = session.info.get(SYSTEM_KEY, False)
    session.info[SYSTEM_KEY] = True
    try:
        yield session
    finally:
        session.info[SYSTEM_KEY] = previous


def organization_id_for_code(session: Session, code: str) -> Optional[uuid.UUID]:
    """Active organization with this code (SECURITY DEFINER lookup, works without context)."""
    return session.execute(text("SELECT public.app_org_for_code(:code)"), {"code": code}).scalar()


def organization_id_for_email(session: Session, email: str) -> Optional[uuid.UUID]:
    """Organization of the account with this e-mail, if any (e-mail is unique across organizations)."""
    return session.execute(text("SELECT public.app_org_for_email(:email)"), {"email": email.strip()}).scalar()


def organization_id_for_user(session: Session, user_id: uuid.UUID) -> Optional[uuid.UUID]:
    return session.execute(text("SELECT public.app_org_for_user(:user_id)"), {"user_id": user_id}).scalar()


@event.listens_for(Session, "after_begin")
def _begin_with_context(session: Session, transaction, connection) -> None:
    organization_id = session.info.get(ORG_KEY)
    if organization_id is not None:
        _apply_database_context(connection, organization_id)


def _touches_tenant_table(state: ORMExecuteState) -> bool:
    mappers = state.all_mappers
    if not mappers:
        # Column-only statements (e.g. select(func.count(Model.id))) may not
        # report mappers; inspect the FROM clauses instead.
        froms = getattr(state.statement, "get_final_froms", lambda: [])()
        tables = {getattr(f, "name", None) for f in froms}
        return any(t in _tenant_tables() for t in tables)
    return any(issubclass(m.class_, TenantScoped) for m in mappers)


_TENANT_TABLES: set[str] = set()


def _tenant_tables() -> set[str]:
    if not _TENANT_TABLES:
        from app.db.base import Base

        for mapper in Base.registry.mappers:
            if issubclass(mapper.class_, TenantScoped):
                _TENANT_TABLES.add(mapper.local_table.name)
    return _TENANT_TABLES


@event.listens_for(Session, "do_orm_execute")
def _scope_statement(state: ORMExecuteState) -> None:
    if not (state.is_select or state.is_update or state.is_delete):
        return
    session = state.session
    if session.info.get(SYSTEM_KEY):
        return
    organization_id = session.info.get(ORG_KEY)
    if organization_id is None:
        if _touches_tenant_table(state):
            raise TenantContextError("no organization context for a tenant table")
        return
    state.statement = state.statement.options(
        with_loader_criteria(
            TenantScoped,
            lambda cls: cls.organization_id == organization_id,
            include_aliases=True,
        )
    )


@event.listens_for(Session, "before_flush")
def _stamp_new_rows(session: Session, flush_context, instances) -> None:
    organization_id = session.info.get(ORG_KEY)
    system = session.info.get(SYSTEM_KEY, False)
    for obj in session.new:
        if not isinstance(obj, TenantScoped):
            continue
        if obj.organization_id is None:
            if organization_id is None:
                raise TenantContextError(
                    f"no organization for a new {type(obj).__name__} row"
                )
            obj.organization_id = organization_id
        elif organization_id is not None and obj.organization_id != organization_id and not system:
            raise TenantContextError(
                f"a new {type(obj).__name__} row names another organization"
            )
    for obj in session.dirty:
        if isinstance(obj, TenantScoped):
            history = inspect(obj).attrs.organization_id.history
            if history.has_changes() and history.deleted and history.deleted[0] is not None:
                raise TenantContextError("organization_id of an existing row cannot change")
