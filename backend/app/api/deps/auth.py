from typing import Callable, FrozenSet
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from app.api.deps.db import get_db
from app.core.security import decode_access_token
from app.core.tenancy import organization_id_for_user, set_organization
from app.models.organization import Organization
from app.models.user import User
from app.repositories.user import user_repo
from app.services import demo

# auto_error=False lets this dependency return a consistent 401 instead of
# FastAPI's default 403 when the Authorization header is missing.
bearer_scheme = HTTPBearer(auto_error=False)

_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Not authenticated",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _UNAUTHORIZED

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = UUID(str(payload.get("sub")))
    except (InvalidTokenError, TypeError, ValueError):
        raise _UNAUTHORIZED

    # The organization is not known until the account is found (enterprise Q-01):
    # a SECURITY DEFINER lookup returns only its organization id, then the
    # account is read inside that organization (ORM filter + RLS).
    organization_id = organization_id_for_user(db, user_id)
    if organization_id is None:
        raise _UNAUTHORIZED
    set_organization(db, organization_id)
    user = user_repo.get(db, user_id)
    if not user:
        raise _UNAUTHORIZED
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )
    bind_organization(db, user)
    return user


def bind_organization(db: Session, user: User) -> None:
    """Scope the session to the account's organization; refuse a disabled one."""
    organization = db.get(Organization, user.organization_id)
    if organization is None or not organization.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organization is inactive",
        )
    demo.refuse_on_production(organization)  # SM-K-Q3: sign-in and every request
    set_organization(db, user.organization_id)


def require_roles(*roles: str) -> Callable[..., User]:
    """Build a dependency that allows only the supplied roles.

    Roles are read from the database user, never from token claims or request
    data. This prevents a caller from granting itself a role.
    """
    allowed: FrozenSet[str] = frozenset(role.strip().upper() for role in roles)
    if not allowed:
        raise ValueError("At least one role is required")

    def role_dependency(current_user: User = Depends(get_current_user)) -> User:
        if (current_user.role or "").upper() not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return current_user

    return role_dependency
