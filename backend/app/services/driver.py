from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories.driver import driver_repo
from app.services import audit
from app.models.driver import Driver
from app.schemas.driver import DriverCreate, DriverUpdate

DRIVER_ROLE = "DRIVER"
DRIVER_ROLE_REQUIRED = "Only a user with role DRIVER can be linked to a driver profile"


class DriverService:
    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        status: Optional[str] = None,
    ):
        drivers = driver_repo.get_multi(
            db, skip=skip, limit=limit, search=search, status=status
        )
        total = driver_repo.count(db, search=search, status=status)
        return {"items": drivers, "total": total, "skip": skip, "limit": limit}

    def get(self, db: Session, driver_id: UUID):
        driver = driver_repo.get(db, driver_id)
        if not driver:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Driver not found",
            )
        return driver

    def create(self, db: Session, driver_in: DriverCreate, actor=None):
        # Locked so a concurrent role change (PUT /users) cannot slip between
        # the role check below and the insert.
        user = (
            db.query(User).filter(User.id == driver_in.user_id).with_for_update().first()
        )
        if not user:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

        # Approved decision (TASK 19, D-14 / BUG-02 option A): only an account
        # whose role is DRIVER may be linked to a Driver profile.
        if (user.role or "").strip().upper() != DRIVER_ROLE:
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail=DRIVER_ROLE_REQUIRED,
            )

        if driver_repo.get_by_user_id(db, driver_in.user_id):
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail="Driver already exists for this user",
            )

        if driver_repo.get_by_license(db, driver_in.license_number):
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail="License number already exists",
            )

        obj_data = driver_in.model_dump(exclude={"phone"})

        # Phone is stored on the linked user because the confirmed drivers
        # table does not contain a phone column (DATABASE.md §3.2/§3.3).
        if driver_in.phone is not None:
            user.phone = driver_in.phone

        try:
            audit.stage(
                db, actor, "driver.create", new_of=Driver,
                after={"user_id": driver_in.user_id, "license_number": driver_in.license_number,
                       "license_class": driver_in.license_class},
            )
            return driver_repo.create(db, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def update(self, db: Session, driver_id: UUID, driver_in: DriverUpdate):
        driver = self.get(db, driver_id)

        if driver_in.license_number:
            existing = driver_repo.get_by_license(db, driver_in.license_number)
            if existing and existing.id != driver.id:
                raise HTTPException(
                    status_code=http_status.HTTP_409_CONFLICT,
                    detail="License number already exists",
                )

        obj_data = driver_in.model_dump(exclude_unset=True, exclude={"phone"})
        obj_data = {field: value for field, value in obj_data.items() if value is not None}
        if "status" in obj_data:
            self._ensure_status_allowed(driver, obj_data["status"])

        if driver_in.phone is not None:
            driver.user.phone = driver_in.phone

        try:
            return driver_repo.update(db, driver, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def update_status(self, db: Session, driver_id: UUID, new_status: str):
        driver = self.get(db, driver_id)

        # Status values and transitions are not finalized by the business.
        # Validate shape only; do not enforce an invented list or workflow.
        normalized = new_status.strip()
        if not normalized:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail="Status must not be empty",
            )
        if len(normalized) > 20:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail="Status must be at most 20 characters",
            )

        self._ensure_status_allowed(driver, normalized)
        try:
            return driver_repo.update(db, driver, {"status": normalized})
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    @staticmethod
    def _ensure_status_allowed(driver: Driver, new_status: str) -> None:
        """TASK 21: a profile kept after its account left the DRIVER role stays
        inactive; it can be activated only once the account is DRIVER again."""
        if new_status.strip().upper() == "ACTIVE" and (driver.user is None or driver.user.role != DRIVER_ROLE):
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail="Only a driver profile whose account has the DRIVER role can be ACTIVE",
            )

    @staticmethod
    def _integrity_error(exc: IntegrityError) -> HTTPException:
        message = str(exc.orig).lower()
        if "drivers_user_id_fkey" in message or "foreign key" in message:
            return HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )
        if "phone" in message:
            return HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail="Phone number already used by another account",
            )
        if "license_number" in message:
            return HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail="License number already exists",
            )
        if "user_id" in message:
            return HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail="Driver already exists for this user",
            )
        return HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Driver data conflicts with existing data",
        )


driver_service = DriverService()
