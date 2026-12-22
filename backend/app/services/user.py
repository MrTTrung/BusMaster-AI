"""User management (TASK 19, D-14 approved principle).

Only ADMIN reaches these operations (enforced by the router). Guards that
prevent privilege escalation or locking the system out:

- CUSTOMER is never created or assigned here, and a CUSTOMER account's role
  is not changed (customer registration is an OPEN decision, D-14).
- An admin cannot change their own role or deactivate themselves.
- The last active ADMIN cannot be demoted or deactivated.
- A user linked to a Driver profile must keep the DRIVER role (approved
  TASK 19 rule: only DRIVER accounts own driver profiles).

Every write first takes one transaction-level advisory lock, then the target
user's row lock, then (when admins are affected) the active-admin rows. The
single advisory lock serialises user writes, so two admins acting on each
other at the same time cannot deadlock or both pass the same guard.
"""

from typing import Any, Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy import func, or_, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.customer import Customer
from app.models.driver import Driver
from app.models.user import User
from app.schemas.user import UserAdminResponse, UserCreate, UserUpdate
from app.services import audit

USER_AUDIT_FIELDS = ("full_name", "email", "phone", "role", "is_active")

ADMIN = "ADMIN"
DRIVER = "DRIVER"
CUSTOMER = "CUSTOMER"
NOT_NULL_FIELDS = ("full_name", "email", "role")
USER_WRITE_LOCK = "users:write"


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail=detail)


def _unprocessable(detail: str) -> HTTPException:
    return HTTPException(status_code=422, detail=detail)


class UserService:
    # ---- reads -------------------------------------------------------------
    def to_response(self, db: Session, user: User) -> UserAdminResponse:
        driver_id = db.query(Driver.id).filter(Driver.user_id == user.id).scalar()
        customer_id = db.query(Customer.id).filter(Customer.user_id == user.id).scalar()
        data = UserAdminResponse.model_validate(user)
        return data.model_copy(update={"driver_id": driver_id, "customer_id": customer_id})

    def get(self, db: Session, user_id: UUID) -> User:
        user = db.get(User, user_id)
        if not user:
            raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="User not found")
        return user

    def get_multi(
        self,
        db: Session,
        *,
        skip: int,
        limit: int,
        search: Optional[str],
        role: Optional[str],
        is_active: Optional[bool],
    ) -> dict[str, Any]:
        query = db.query(User)
        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            query = query.filter(
                or_(
                    func.lower(User.full_name).like(term),
                    func.lower(User.email).like(term),
                    func.coalesce(User.phone, "").like(term),
                )
            )
        if role:
            normalized = role.strip().upper()
            if normalized not in (ADMIN, "STAFF", DRIVER, CUSTOMER):
                raise _unprocessable("Unknown role filter")
            query = query.filter(User.role == normalized)
        if is_active is not None:
            query = query.filter(User.is_active.is_(is_active))
        total = query.count()
        users = (
            query.order_by(User.created_at.desc(), User.id)
            .offset(skip)
            .limit(limit)
            .all()
        )
        return {
            "items": [self.to_response(db, u) for u in users],
            "total": total,
            "skip": skip,
            "limit": limit,
        }

    # ---- writes ------------------------------------------------------------
    def create(self, db: Session, user_in: UserCreate, actor: Optional[User] = None) -> User:
        self._serialize_writes(db)
        self._ensure_email_free(db, user_in.email, exclude_id=None)
        user = User(
            full_name=user_in.full_name,
            email=user_in.email,
            phone=user_in.phone,
            role=user_in.role,
            password_hash=hash_password(user_in.password),
            is_active=user_in.is_active,
        )
        db.add(user)
        audit.stage(
            db, actor, "user.create", target=user,
            after=lambda u: audit.snapshot(u, USER_AUDIT_FIELDS),
        )
        return self._commit(db, user)

    def update(self, db: Session, user_id: UUID, user_in: UserUpdate, actor: User) -> User:
        data = user_in.model_dump(exclude_unset=True)
        for field in NOT_NULL_FIELDS:
            if field in data and data[field] is None:
                raise _unprocessable(f"{field} cannot be null")

        self._serialize_writes(db)
        self._ensure_actor_still_admin(db, actor)
        user = self._lock_user(db, user_id)
        new_role = data.get("role")
        if new_role is not None and new_role != user.role:
            self._check_role_change(db, user, new_role, actor)
        if "email" in data and data["email"].lower() != user.email.lower():
            self._ensure_email_free(db, data["email"], exclude_id=user.id)

        before = audit.snapshot(user, data.keys())
        for field, value in data.items():
            setattr(user, field, value)
        audit.stage(
            db, actor, "user.role_change" if "role" in data and before.get("role") != data["role"] else "user.update",
            target=user, before=before, after=lambda u, keys=tuple(data.keys()): audit.snapshot(u, keys),
        )
        user.updated_at = func.now()
        return self._commit(db, user)

    def set_active(self, db: Session, user_id: UUID, is_active: bool, actor: User) -> User:
        self._serialize_writes(db)
        self._ensure_actor_still_admin(db, actor)
        user = self._lock_user(db, user_id)
        if not is_active and user.is_active:
            if user.id == actor.id:
                db.rollback()
                raise _conflict("You cannot deactivate your own account")
            if user.role == ADMIN:
                self._ensure_other_active_admin(db, user)
        audit.stage(
            db, actor, "user.activate" if is_active else "user.deactivate", target=user,
            before={"is_active": user.is_active}, after={"is_active": is_active},
        )
        user.is_active = is_active
        user.updated_at = func.now()
        return self._commit(db, user)

    # ---- guards ------------------------------------------------------------
    def _check_role_change(self, db: Session, user: User, new_role: str, actor: User) -> None:
        if user.id == actor.id:
            db.rollback()
            raise _conflict("You cannot change your own role")
        if user.role == CUSTOMER:
            db.rollback()
            raise _unprocessable(
                "The role of a CUSTOMER account cannot be changed: customer "
                "account policy is not decided yet (D-14)"
            )
        if new_role != DRIVER and db.query(Driver.id).filter(Driver.user_id == user.id).first():
            db.rollback()
            raise _conflict(
                "This user is linked to a driver profile and must keep the DRIVER role"
            )
        if user.role == ADMIN and user.is_active:
            self._ensure_other_active_admin(db, user)

    def _ensure_other_active_admin(self, db: Session, user: User) -> None:
        active_admin_ids = [
            row[0]
            for row in db.query(User.id)
            .filter(User.role == ADMIN, User.is_active.is_(True))
            .order_by(User.id)
            .with_for_update()
            .all()
        ]
        if not [uid for uid in active_admin_ids if uid != user.id]:
            db.rollback()
            raise _conflict("The last active ADMIN cannot be demoted or deactivated")

    def _ensure_email_free(self, db: Session, email: str, exclude_id: Optional[UUID]) -> None:
        query = db.query(User.id).filter(func.lower(User.email) == email.lower())
        if exclude_id is not None:
            query = query.filter(User.id != exclude_id)
        if query.first():
            db.rollback()
            raise _conflict("Email already exists")

    @staticmethod
    def _serialize_writes(db: Session) -> None:
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": USER_WRITE_LOCK})
        # The actor was loaded before the lock; re-read rows changed meanwhile.
        db.expire_all()

    @staticmethod
    def _ensure_actor_still_admin(db: Session, actor: User) -> None:
        """The actor may have been demoted or deactivated while waiting."""
        current = db.get(User, actor.id)
        if current is None or not current.is_active or current.role != ADMIN:
            db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
            )

    @staticmethod
    def _lock_user(db: Session, user_id: UUID) -> User:
        user = db.query(User).filter(User.id == user_id).with_for_update().first()
        if not user:
            db.rollback()
            raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="User not found")
        return user

    @staticmethod
    def _commit(db: Session, user: User) -> User:
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            if "email" in str(exc.orig).lower():
                raise _conflict("Email already exists") from exc
            raise
        db.refresh(user)
        return user


user_service = UserService()
