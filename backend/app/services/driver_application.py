"""Driver membership applications (TASK 21).

A CUSTOMER applies; only an ADMIN decides. Approval, in one transaction:
role CUSTOMER -> DRIVER, driver profile created (or the account's earlier
profile re-used) with status INACTIVE until ADMIN/STAFF activate it (owner
decision 2026-12-22), application APPROVED with reviewer and time, audit rows.
Any failure rolls everything back. Rejection never changes the role.

The account's Customer profile and bookings are kept on approval (history).
User writes share UserService's advisory lock, so an approval cannot race an
ADMIN role change of the same account.
"""

from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.driver import Driver
from app.models.driver_application import DriverApplication
from app.models.user import User
from app.schemas.driver_application import (
    DriverApplicationApprove,
    DriverApplicationCreate,
    DriverApplicationReject,
    DriverApplicationResponse,
)
from app.services import audit
from app.services.user import UserService

PENDING, APPROVED, REJECTED, CANCELLED = "PENDING", "APPROVED", "REJECTED", "CANCELLED"
CUSTOMER, DRIVER = "CUSTOMER", "DRIVER"
NEW_DRIVER_STATUS = "INACTIVE"  # owner decision: activated later by ADMIN/STAFF
APPLICATION_FIELDS = ("license_number", "license_class", "license_expiry", "experience_years", "status")


def _http(code: int, detail: str) -> HTTPException:
    return HTTPException(status_code=code, detail=detail)


class DriverApplicationService:
    # ---- applicant -----------------------------------------------------------
    def submit(self, db: Session, user: User, data: DriverApplicationCreate) -> DriverApplication:
        account = db.query(User).filter(User.id == user.id).with_for_update().one()
        if not account.phone:
            db.rollback()
            raise _http(422, "Vui lòng cập nhật số điện thoại trong hồ sơ trước khi gửi đơn")
        if self._pending_of(db, account.id):
            db.rollback()
            raise _http(409, "Bạn đã có một đơn đang chờ duyệt")
        taken = db.query(Driver.id).filter(
            func.upper(Driver.license_number) == data.license_number, Driver.user_id != account.id
        ).first()
        if taken:
            db.rollback()
            raise _http(409, "Số giấy phép lái xe này đã thuộc về một tài xế khác")
        application = DriverApplication(
            user_id=account.id,
            full_name=account.full_name,
            phone=account.phone,
            status=PENDING,
            **data.model_dump(),
        )
        db.add(application)
        audit.stage(
            db, account, "driver_application.submit", target=application,
            after=lambda a: audit.snapshot(a, APPLICATION_FIELDS),
        )
        self._commit(db, "Bạn đã có một đơn đang chờ duyệt")
        db.refresh(application)
        return application

    def list_mine(self, db: Session, user: User) -> list[DriverApplication]:
        return (
            db.query(DriverApplication)
            .filter(DriverApplication.user_id == user.id)
            .order_by(DriverApplication.created_at.desc())
            .all()
        )

    def cancel(self, db: Session, user: User, application_id: UUID) -> DriverApplication:
        application = self._lock(db, application_id)
        if application.user_id != user.id:
            db.rollback()
            raise _http(404, "Không tìm thấy đơn")  # do not reveal other users' applications
        if application.status != PENDING:
            db.rollback()
            raise _http(409, "Chỉ hủy được đơn đang chờ duyệt")
        audit.stage(db, user, "driver_application.cancel", target=application,
                    before={"status": PENDING}, after={"status": CANCELLED})
        application.status = CANCELLED
        application.updated_at = func.now()
        self._commit(db)
        db.refresh(application)
        return application

    # ---- ADMIN ---------------------------------------------------------------
    def list_all(self, db: Session, *, status: Optional[str], search: Optional[str], skip: int, limit: int) -> dict:
        query = db.query(DriverApplication).join(User, User.id == DriverApplication.user_id)
        if status:
            normalized = status.strip().upper()
            if normalized not in (PENDING, APPROVED, REJECTED, CANCELLED):
                raise _http(422, "Trạng thái lọc không hợp lệ")
            query = query.filter(DriverApplication.status == normalized)
        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            query = query.filter(or_(
                func.lower(DriverApplication.full_name).like(term),
                DriverApplication.phone.like(term),
                func.lower(DriverApplication.license_number).like(term),
                func.lower(User.email).like(term),
            ))
        total = query.count()
        rows = query.order_by(DriverApplication.created_at.desc(), DriverApplication.id).offset(skip).limit(limit).all()
        return {"items": [self.admin_view(db, a) for a in rows], "total": total, "skip": skip, "limit": limit}

    def get(self, db: Session, application_id: UUID) -> DriverApplication:
        application = db.get(DriverApplication, application_id)
        if not application:
            raise _http(404, "Không tìm thấy đơn")
        return application

    def approve(self, db: Session, actor: User, application_id: UUID, data: DriverApplicationApprove) -> DriverApplication:
        UserService._serialize_writes(db)
        UserService._ensure_actor_still_admin(db, actor)
        application = self._lock(db, application_id)
        self._ensure_pending(db, application)
        user = db.query(User).filter(User.id == application.user_id).with_for_update().first()
        if user is None or not user.is_active:
            db.rollback()
            raise _http(409, "Tài khoản gửi đơn không còn hoạt động")
        if user.role != CUSTOMER:
            db.rollback()
            raise _http(409, f"Tài khoản gửi đơn hiện là {user.role}, không còn là CUSTOMER")
        if application.license_expiry <= date.today():
            db.rollback()
            raise _http(409, "Giấy phép lái xe trong đơn đã hết hạn")
        taken = db.query(Driver.id).filter(
            func.upper(Driver.license_number) == application.license_number.upper(), Driver.user_id != user.id
        ).first()
        if taken:
            db.rollback()
            raise _http(409, "Số giấy phép lái xe này đã thuộc về một tài xế khác")

        license_fields = {
            "license_number": application.license_number,
            "license_class": application.license_class,
            "license_expiry": application.license_expiry,
            "status": NEW_DRIVER_STATUS,
        }
        driver = db.query(Driver).filter(Driver.user_id == user.id).with_for_update().first()
        if driver is None:  # first time
            driver = Driver(user_id=user.id, **license_fields)
            db.add(driver)
            driver_action = "driver.create"
        else:  # former driver whose profile was kept: re-use it (history stays linked)
            for field, value in license_fields.items():
                setattr(driver, field, value)
            driver.updated_at = func.now()
            driver_action = "driver.update"
        db.flush()

        audit.stage(db, actor, "user.role_change", target=user,
                    before={"role": CUSTOMER}, after={"role": DRIVER},
                    reason="Driver application approved", application_id=application.id)
        audit.stage(db, actor, driver_action, target=driver,
                    after=lambda d: audit.snapshot(d, ("user_id", "license_number", "license_class", "status")),
                    application_id=application.id)
        audit.stage(db, actor, "driver_application.approve", target=application,
                    before={"status": PENDING}, after={"status": APPROVED, "driver_id": str(driver.id)},
                    note=data.note)
        user.role = DRIVER
        user.updated_at = func.now()
        application.status = APPROVED
        application.decision_reason = data.note
        application.reviewed_by = actor.id
        application.reviewed_at = func.now()
        application.driver_id = driver.id
        application.updated_at = func.now()
        self._commit(db)
        db.refresh(application)
        return application

    def reject(self, db: Session, actor: User, application_id: UUID, data: DriverApplicationReject) -> DriverApplication:
        UserService._serialize_writes(db)
        UserService._ensure_actor_still_admin(db, actor)
        application = self._lock(db, application_id)
        self._ensure_pending(db, application)
        audit.stage(db, actor, "driver_application.reject", target=application,
                    before={"status": PENDING}, after={"status": REJECTED}, reason=data.reason)
        application.status = REJECTED
        application.decision_reason = data.reason
        application.reviewed_by = actor.id
        application.reviewed_at = func.now()
        application.updated_at = func.now()
        self._commit(db)
        db.refresh(application)
        return application

    # ---- views ---------------------------------------------------------------
    @staticmethod
    def applicant_view(application: DriverApplication) -> DriverApplicationResponse:
        return DriverApplicationResponse.model_validate(application)

    @staticmethod
    def admin_view(db: Session, application: DriverApplication) -> DriverApplicationResponse:
        applicant = application.applicant
        reviewer = application.reviewer
        return DriverApplicationResponse.model_validate(application).model_copy(update={
            "applicant_email": applicant.email if applicant else None,
            "applicant_role": applicant.role if applicant else None,
            "reviewer_name": reviewer.full_name if reviewer else None,
        })

    # ---- helpers -------------------------------------------------------------
    @staticmethod
    def _pending_of(db: Session, user_id: UUID) -> Optional[UUID]:
        return db.query(DriverApplication.id).filter(
            DriverApplication.user_id == user_id, DriverApplication.status == PENDING
        ).scalar()

    @staticmethod
    def _lock(db: Session, application_id: UUID) -> DriverApplication:
        application = (
            db.query(DriverApplication).filter(DriverApplication.id == application_id).with_for_update().first()
        )
        if not application:
            db.rollback()
            raise _http(404, "Không tìm thấy đơn")
        return application

    @staticmethod
    def _ensure_pending(db: Session, application: DriverApplication) -> None:
        if application.status != PENDING:
            status = application.status
            db.rollback()
            raise _http(409, f"Đơn đã được xử lý trước đó (trạng thái {status})")

    @staticmethod
    def _commit(db: Session, pending_conflict: str = "Dữ liệu bị trùng với dữ liệu hiện có") -> None:
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            message = str(exc.orig).lower()
            if "one_pending" in message:
                raise _http(409, pending_conflict) from exc
            if "license_number" in message:
                raise _http(409, "Số giấy phép lái xe này đã thuộc về một tài xế khác") from exc
            raise _http(409, "Dữ liệu bị trùng với dữ liệu hiện có") from exc


driver_application_service = DriverApplicationService()
