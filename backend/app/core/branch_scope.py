"""Branch scope inside a company (Smart Mobility SM-A2, decision SM-02).

- ADMIN: every branch of its company.
- STAFF: only the branch assigned to the account (users.branch_id, read from
  the database on every request by get_current_user). A STAFF account without
  a branch gets nothing: fail closed.
- Other roles have no branch scope; their access is decided per endpoint
  (DRIVER: own trips, CUSTOMER: own bookings, public: published data).

The company boundary is enforced before this (core/tenancy.py and PostgreSQL
row-level security); branch scope only narrows it, never widens it. A branch
id sent by a client is checked against the caller's scope and never trusted.
"""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import HTTPException, status

from app.models.user import User

ALL_BRANCHES = None  # returned for ADMIN

NO_BRANCH_DETAIL = "No branch is assigned to this account"


def branch_scope(user: User) -> Optional[uuid.UUID]:
    """The single branch a STAFF user may use, or ALL_BRANCHES for ADMIN.

    Raises 403 for STAFF without a branch and for any other role.
    """
    role = (user.role or "").upper()
    if role == "ADMIN":
        return ALL_BRANCHES
    if role == "STAFF":
        if user.branch_id is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=NO_BRANCH_DETAIL)
        return user.branch_id
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")


def can_use_branch(user: User, branch_id: uuid.UUID) -> bool:
    scope = branch_scope(user)
    return scope is ALL_BRANCHES or scope == branch_id


def apply_branch_filter(query, column, user: User):
    """Narrow a query on a branch-scoped table to the caller's scope."""
    scope = branch_scope(user)
    return query if scope is ALL_BRANCHES else query.filter(column == scope)


def require_branch(user: User, branch_id: uuid.UUID, *, not_found: str) -> None:
    """A row of another branch behaves like an unknown row (404), as for companies."""
    if not can_use_branch(user, branch_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=not_found)


def branch_for_new_row(user: User, requested: Optional[uuid.UUID]) -> uuid.UUID:
    """Branch of a row being created.

    STAFF: always its own branch; naming another one is refused (403).
    ADMIN: must name a branch (validated against the company by the caller).
    """
    scope = branch_scope(user)
    if scope is ALL_BRANCHES:
        if requested is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="branch_id is required")
        return requested
    if requested is not None and requested != scope:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="STAFF can only use its own branch")
    return scope
