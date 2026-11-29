from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import (
    access_token_expires_in,
    create_access_token,
    verify_password,
)
from app.repositories.user import user_repo
from app.schemas.auth import LoginRequest, TokenResponse, UserResponse

# Deliberately identical for an unknown email and a wrong password so the
# endpoint does not reveal whether an account exists.
INVALID_CREDENTIALS_DETAIL = "Incorrect email or password"


class AuthService:
    def authenticate(self, db: Session, email: str, password: str):
        user = user_repo.get_by_email(db, email)
        if not user or not verify_password(password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=INVALID_CREDENTIALS_DETAIL,
                headers={"WWW-Authenticate": "Bearer"},
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is inactive",
            )
        return user

    def login(self, db: Session, login_in: LoginRequest) -> TokenResponse:
        user = self.authenticate(db, login_in.email, login_in.password)
        token = create_access_token(subject=user.id, role=user.role)
        return TokenResponse(
            access_token=token,
            expires_in=access_token_expires_in(),
            user=UserResponse.model_validate(user),
        )


auth_service = AuthService()
