"""User management (TASK 19, D-14 approved principle).

Only ADMIN reaches these operations (enforced by the router). Guards that
prevent privilege escalation or locking the system out:

- CUSTOMER accounts are not created here (public registration, TASK 21), but
  an ADMIN may change any other account's role, CUSTOMER included, with a
  reason that goes to the audit log (TASK 21, option B).
- An admin cannot change their own role or deactivate themselves.
- The last active ADMIN cannot be demoted or deactivated.
- Driver profiles are never deleted (trip history). Leaving DRIVER is refused
  while the driver has unfinished trips; otherwise the profile is set
  INACTIVE. Returning to DRIVER reactivates it (owner decision 2026-12-22).
  Only a DRIVER account can hold an ACTIVE profile (services/driver.py).
- Becoming CUSTOMER creates a Customer profile when there is none; an
  account that leaves CUSTOMER keeps its Customer profile and bookings, and
  its PENDING driver application is cancelled.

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
from app.models.driver_application import DriverApplication
from app.models.trip import Trip
from app.models.user import User
from app.schemas.user import UserAdminResponse, UserCreate, UserUpdate
from app.services import audit

USER_AUDIT_FIELDS = ("full_name", "email", "phone", "role", "is_active")

ADMIN = "ADMIN"
DRIVER = "DRIVER"
STAFF_ROLE = "STAFF"
CUSTOMER = "CUSTOMER"
NOT_NULL_FIELDS = ("full_name", "email", "role")
USER_WRITE_LOCK = "users:write"
FINISHED_TRIP_STATUSES = ("COMPLETED", "CANCELLED")
MIN_REASON_LENGTH = 5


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
        reason = data.pop("role_change_reason", None)
        for field in NOT_NULL_FIELDS:
            if field in data and data[field] is None:
                raise _unprocessable(f"{field} cannot be null")

        self._serialize_writes(db)
        self._ensure_actor_still_admin(db, actor)
        user = self._lock_user(db, user_id)
        new_role = data.get("role")
        role_changes = new_role is not None and new_role != user.role
        if role_changes:
            if not reason or len(reason) < MIN_REASON_LENGTH:
                db.rollback()
                raise _unprocessable(
                    f"role_change_reason (at least {MIN_REASON_LENGTH} characters) is required to change a role"
                )
            self._check_role_change(db, user, new_role, actor)
        if "email" in data and data["email"].lower() != user.email.lower():
            self._ensure_email_free(db, data["email"], exclude_id=user.id)

        if role_changes and new_role != STAFF_ROLE and user.branch_id is not None:
            data["branch_id"] = None  # SM-A2: only STAFF accounts carry a branch
        before = audit.snapshot(user, data.keys())
        if role_changes:
            self._apply_role_side_effects(db, user, new_role, actor, reason, data)
        for field, value in data.items():
            setattr(user, field, value)
        extra = {"reason": reason} if role_changes else {}
        audit.stage(
            db, actor, "user.role_change" if role_changes else "user.update",
            target=user, before=before, after=lambda u, keys=tuple(data.keys()): audit.snapshot(u, keys),
            **extra,
        )
        user.updated_at = func.now()
        return self._commit(db, user)

    def set_branch(self, db: Session, user_id: UUID, branch_id: Optional[UUID], actor: User) -> User:
        """SM-A2: ADMIN assigns a STAFF account to an active branch of the company."""
        from app.models.organization import Branch

        self._serialize_writes(db)
        self._ensure_actor_still_admin(db, actor)
        user = self._lock_user(db, user_id)
        if branch_id is not None:
            if user.role != STAFF_ROLE:
                db.rollback()
                raise _unprocessable("Only STAFF accounts are assigned to a branch")
            branch = db.query(Branch).filter(Branch.id == branch_id).first()  # own company only (tenancy)
            if branch is None:
                db.rollback()
                raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="Branch not found")
            if not branch.is_active:
                db.rollback()
                raise _conflict("The branch is inactive")
        audit.stage(
            db, actor, "user.branch_assign", target=user,
            before={"branch_id": str(user.branch_id) if user.branch_id else None},
            after={"branch_id": str(branch_id) if branch_id else None},
        )
        user.branch_id = branch_id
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
        driver_id = db.query(Driver.id).filter(Driver.user_id == user.id).scalar()
        if user.role == DRIVER and new_role != DRIVER and driver_id is not None:
            unfinished = (
                db.query(func.count(Trip.id))
                .filter(Trip.driver_id == driver_id, func.upper(Trip.status).notin_(FINISHED_TRIP_STATUSES))
                .scalar()
            )
            if unfinished:
                db.rollback()
                raise _conflict(
                    f"This driver still has {unfinished} unfinished trip(s); reassign or complete them first"
                )
        if user.role == ADMIN and user.is_active:
            self._ensure_other_active_admin(db, user)

    def _apply_role_side_effects(
        self, db: Session, user: User, new_role: str, actor: User, reason: str, data: dict
    ) -> None:
        """Keep Driver/Customer profiles consistent with the new role (same transaction)."""
        driver = db.query(Driver).filter(Driver.user_id == user.id).with_for_update().first()
        if driver is not None:
            target_status = "ACTIVE" if new_role == DRIVER else "INACTIVE"
            if (driver.status or "").upper() != target_status:
                audit.stage(db, actor, "driver.status_change", target=driver,
                            before={"status": driver.status}, after={"status": target_status},
                            reason=f"Account role changed to {new_role}")
                driver.status = target_status
                driver.updated_at = func.now()
        if new_role == CUSTOMER and not db.query(Customer.id).filter(Customer.user_id == user.id).first():
            phone = data.get("phone", user.phone)
            if not phone:
                db.rollback()
                raise _unprocessable("A phone number is required to create the customer profile")
            customer = Customer(
                user_id=user.id, full_name=data.get("full_name", user.full_name),
                phone=phone, email=data.get("email", user.email),
            )
            db.add(customer)
            audit.stage(db, actor, "customer.create", new_of=Customer,
                        after={"user_id": str(user.id)}, reason="Account role changed to CUSTOMER")
        if user.role == CUSTOMER:
            pending = (
                db.query(DriverApplication)
                .filter(DriverApplication.user_id == user.id, DriverApplication.status == "PENDING")
                .with_for_update()
                .all()
            )
            for application in pending:
                audit.stage(db, actor, "driver_application.cancel", target=application,
                            before={"status": "PENDING"}, after={"status": "CANCELLED"},
                            reason=f"Account role changed to {new_role}")
                application.status = "CANCELLED"
                application.decision_reason = f"Vai trò tài khoản đã được ADMIN đổi sang {new_role}"
                application.reviewed_by = actor.id
                application.reviewed_at = func.now()
                application.updated_at = func.now()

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
            message = str(exc.orig).lower()
            if "phone" in message:
                raise _conflict("Phone number already used by another account") from exc
            if "email" in message:
                raise _conflict("Email already exists") from exc
            raise
        db.refresh(user)
        return user


user_service = UserService()
