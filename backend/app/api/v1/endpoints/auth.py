from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.schemas.account import ChangePasswordRequest, RegisterRequest
from app.services.account import account_service, register_limiter

from app.api.deps.auth import bind_organization, get_current_user
from app.api.deps.tenant import get_public_db, public_organization_id
from app.core.tenancy import organization_id_for_email, set_organization
from app.api.deps.db import get_db
from app.core.rate_limit import login_limiter
from app.repositories.user import user_repo
from app.services import audit, demo
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse, UserResponse
from app.services.auth import INVALID_CREDENTIALS_DETAIL, auth_service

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
        # E-mail is unique across organizations; the account decides the
        # organization (enterprise Q-01). Unknown e-mail -> the same 401.
        organization_id = organization_id_for_email(db, login_in.email)
        if organization_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=INVALID_CREDENTIALS_DETAIL,
                headers={"WWW-Authenticate": "Bearer"},
            )
        set_organization(db, organization_id)
        result = auth_service.login(db, login_in)
        account = user_repo.get_by_email(db, login_in.email)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            login_limiter.record_failure(ip, login_in.email)
            _audit_login(db, "auth.login_failed", login_in.email)
        raise
    bind_organization(db, account)
    result.user.organization_is_demo = demo.is_demo(db, account.organization_id)  # SM-K banner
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
    db.rollback()  # drop any context of the failed attempt
    from app.core.tenancy import clear_organization

    clear_organization(db)
    organization_id = organization_id_for_email(db, email)
    known = organization_id is not None
    if organization_id is None:
        organization_id = public_organization_id(db)
    if organization_id is None:  # no organization to file the event under
        return
    set_organization(db, organization_id)
    account = user_repo.get_by_email(db, email) if known else None
    audit.stage(
        db, None, action,
        target_type="users", target_id=account.id if account else None,
        known_account=account is not None,
    )
    db.commit()


@router.get("/me", response_model=UserResponse)
@router.get("/me/", response_model=UserResponse, include_in_schema=False)
def read_current_user(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    response = UserResponse.model_validate(current_user)
    response.organization_is_demo = demo.is_demo(db, current_user.organization_id)  # SM-K banner
    return response


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(register_in: RegisterRequest, request: Request, db: Session = Depends(get_public_db)):
    """Public sign-up (TASK 21). The account is always a CUSTOMER; a request
    that carries ``role`` or any other unknown field is refused (422)."""
    ip = request.client.host if request.client else "unknown"
    retry_after = register_limiter.blocked_for(ip, "")
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Bạn đã đăng ký quá nhiều lần. Vui lòng thử lại sau.",
            headers={"Retry-After": str(retry_after)},
        )
    register_limiter.record_failure(ip, "")
    user = account_service.register(db, register_in)
    return UserResponse.model_validate(user)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    data: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Any signed-in account; the current password is required."""
    account_service.change_password(db, current_user, data)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
