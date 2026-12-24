"""Self-service account operations (TASK 21).

- register: anyone may create an account; the role is always CUSTOMER and a
  Customer profile is created in the same transaction. Registration never
  attaches to an existing Customer record (that would hand someone else's
  booking history to whoever types their phone number).
- own profile: name and phone only, kept in sync on User and Customer.
- password change: requires the current password.

Uniqueness: e-mail (existing unique column, stored lower-case) and phone
(uq_users_phone_canonical). The checks run under the same advisory lock as
ADMIN user writes; the database constraints are the final guard against
concurrent requests (IntegrityError -> 409).
"""

from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import LoginAttemptLimiter
from app.core.security import hash_password, verify_password
from app.models.customer import Customer
from app.models.user import User
from app.schemas.account import (
    ChangePasswordRequest,
    MyProfileResponse,
    MyProfileUpdate,
    RegisterRequest,
    canonical_phone,
)
from app.services import audit
from app.services.user import UserService

CUSTOMER = "CUSTOMER"
EMAIL_TAKEN = "Email này đã được sử dụng cho một tài khoản khác"
PHONE_TAKEN = "Số điện thoại này đã được sử dụng cho một tài khoản khác"
PROFILE_FIELDS = ("full_name", "phone")

# Every registration attempt counts (not only failures): per client IP.
register_limiter = LoginAttemptLimiter(
    max_failures=0,
    max_failures_per_ip=settings.REGISTER_MAX_PER_IP,
    window_seconds=settings.REGISTER_WINDOW_SECONDS,
)


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail=detail)


class AccountService:
    # ---- registration --------------------------------------------------------
    def register(self, db: Session, data: RegisterRequest) -> User:
        UserService._serialize_writes(db)
        self._ensure_email_free(db, data.email)
        self._ensure_phone_free(db, data.phone, exclude_id=None)
        user = User(
            full_name=data.full_name,
            email=data.email,
            phone=data.phone,
            password_hash=hash_password(data.password),
            role=CUSTOMER,  # never taken from the request
            is_active=True,
        )
        db.add(user)
        # The checks above see only this organization (RLS); an email or phone
        # used in another one surfaces here as a unique violation -> 409.
        self._commit(db, flush_only=True)
        db.add(Customer(user_id=user.id, full_name=data.full_name, phone=data.phone, email=data.email))
        audit.stage(
            db, user, "user.register", target=user,
            after=lambda u: audit.snapshot(u, ("full_name", "email", "phone", "role")),
        )
        self._commit(db)
        db.refresh(user)
        return user

    # ---- own profile ---------------------------------------------------------
    def profile(self, db: Session, user: User) -> MyProfileResponse:
        customer_id = db.query(Customer.id).filter(Customer.user_id == user.id).scalar()
        return MyProfileResponse.model_validate(user, from_attributes=True).model_copy(
            update={"customer_id": customer_id}
        )

    def update_profile(self, db: Session, user: User, data: MyProfileUpdate) -> MyProfileResponse:
        changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
        if not changes:
            return self.profile(db, user)
        UserService._serialize_writes(db)
        current = db.query(User).filter(User.id == user.id).with_for_update().one()
        if "phone" in changes:
            self._ensure_phone_free(db, changes["phone"], exclude_id=current.id)
        before = audit.snapshot(current, changes.keys())
        for field, value in changes.items():
            setattr(current, field, value)
        current.updated_at = func.now()
        customer = db.query(Customer).filter(Customer.user_id == current.id).with_for_update().first()
        if customer is not None:
            for field, value in changes.items():
                setattr(customer, field, value)
        audit.stage(db, current, "user.profile_update", target=current, before=before, after=dict(changes))
        self._commit(db)
        db.refresh(current)
        return self.profile(db, current)

    # ---- password ------------------------------------------------------------
    def change_password(self, db: Session, user: User, data: ChangePasswordRequest) -> None:
        current = db.query(User).filter(User.id == user.id).with_for_update().one()
        if not verify_password(data.current_password, current.password_hash):
            db.rollback()
            raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail="Mật khẩu hiện tại không đúng")
        if verify_password(data.new_password, current.password_hash):
            db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST, detail="Mật khẩu mới phải khác mật khẩu hiện tại"
            )
        current.password_hash = hash_password(data.new_password)
        current.updated_at = func.now()
        audit.stage(db, current, "user.password_change", target=current)
        self._commit(db)

    # ---- helpers -------------------------------------------------------------
    @staticmethod
    def _ensure_email_free(db: Session, email: str) -> None:
        if db.query(User.id).filter(func.lower(User.email) == email.lower()).first():
            db.rollback()
            raise _conflict(EMAIL_TAKEN)

    @staticmethod
    def _ensure_phone_free(db: Session, phone: str, exclude_id: Optional[UUID]) -> None:
        query = db.query(User.id).filter(
            func.regexp_replace(User.phone, r"^\+84", "0") == canonical_phone(phone)
        )
        if exclude_id is not None:
            query = query.filter(User.id != exclude_id)
        if query.first():
            db.rollback()
            raise _conflict(PHONE_TAKEN)

    @staticmethod
    def _commit(db: Session, flush_only: bool = False) -> None:
        try:
            db.flush() if flush_only else db.commit()
        except IntegrityError as exc:
            db.rollback()
            message = str(exc.orig).lower()
            if "phone" in message:
                raise _conflict(PHONE_TAKEN) from exc
            if "email" in message:
                raise _conflict(EMAIL_TAKEN) from exc
            raise


account_service = AccountService()
