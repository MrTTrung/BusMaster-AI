from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps.auth import get_current_user
from app.api.deps.db import get_db
from app.core.rate_limit import login_limiter
from app.repositories.user import user_repo
from app.services import audit
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse, UserResponse
from app.services.auth import auth_service

router = APIRouter()


@router.post("/login", response_model=TokenResponse)
@router.post("/login/", response_model=TokenResponse, include_in_schema=False)
def login(login_in: LoginRequest, request: Request, db: Session = Depends(get_db)):
    # The direct peer address is used on purpose: X-Forwarded-For is not
    # trusted unless a reverse proxy is configured to set it (see DEPLOYMENT).
    ip = request.client.host if request.client else "unknown"
    retry_after = login_limiter.blocked_for(ip, login_in.email)
    if retry_after is not None:
        _audit_login(db, "auth.login_throttled", login_in.email)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )
    try:
        result = auth_service.login(db, login_in)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            login_limiter.record_failure(ip, login_in.email)
            _audit_login(db, "auth.login_failed", login_in.email)
        raise
    login_limiter.reset(ip, login_in.email)
    audit.stage(
        db, result.user, "auth.login_success",
        target_type="users", target_id=result.user.id,
    )
    db.commit()
    return result


def _audit_login(db: Session, action: str, email: str) -> None:
    """Failed/throttled login: the target is the account when it exists. The
    typed e-mail is not stored (no unnecessary personal data, D-16)."""
    account = user_repo.get_by_email(db, email)
    audit.stage(
        db, None, action,
        target_type="users", target_id=account.id if account else None,
        known_account=account is not None,
    )
    db.commit()


@router.get("/me", response_model=UserResponse)
@router.get("/me/", response_model=UserResponse, include_in_schema=False)
def read_current_user(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)
