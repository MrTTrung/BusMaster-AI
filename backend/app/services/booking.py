from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.user import User
from app.repositories.booking import booking_repo
from app.schemas.booking import BookingCreate, BookingUpdate

INITIAL_BOOKING_STATUS = "PENDING"
MANAGEMENT_ROLES = frozenset({"ADMIN", "STAFF"})
CUSTOMER_ROLE = "CUSTOMER"


class BookingService:
    def get_multi(
        self,
        db: Session,
        current_user: User,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        status: Optional[str] = None,
    ):
        customer_id: Optional[UUID] = None
        if current_user.role == CUSTOMER_ROLE:
            customer = booking_repo.get_customer_by_user_id(
                db, current_user.id
            )
            if not customer:
                return {
                    "items": [],
                    "total": 0,
                    "skip": skip,
                    "limit": limit,
                }
            customer_id = customer.id
        elif current_user.role not in MANAGEMENT_ROLES:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

        items = booking_repo.get_multi(
            db,
            skip=skip,
            limit=limit,
            search=search,
            status=status,
            customer_id=customer_id,
        )
        total = booking_repo.count(
            db,
            search=search,
            status=status,
            customer_id=customer_id,
        )
        return {"items": items, "total": total, "skip": skip, "limit": limit}

    def get(self, db: Session, booking_id: UUID, current_user: User) -> Booking:
        booking = booking_repo.get(db, booking_id)
        if not booking:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Booking not found",
            )
        self._ensure_can_view(db, current_user, booking)
        return booking

    def create(
        self, db: Session, booking_in: BookingCreate, current_user: User
    ) -> Booking:
        if current_user.role == CUSTOMER_ROLE:
            own_customer = booking_repo.get_customer_by_user_id(
                db, current_user.id
            )
            if not own_customer:
                raise HTTPException(
                    status_code=http_status.HTTP_409_CONFLICT,
                    detail="Customer profile not found for current user",
                )
            if (
                booking_in.customer_id is not None
                and booking_in.customer_id != own_customer.id
            ):
                raise HTTPException(
                    status_code=http_status.HTTP_403_FORBIDDEN,
                    detail="You cannot create a booking for another customer",
                )
            # Prices are business input, not customer-supplied data.
            if (
                booking_in.quoted_price is not None
                or booking_in.confirmed_price is not None
            ):
                raise HTTPException(
                    status_code=http_status.HTTP_403_FORBIDDEN,
                    detail="Customers cannot set booking prices",
                )
            customer = own_customer
        elif current_user.role in MANAGEMENT_ROLES:
            if booking_in.customer_id is None:
                raise HTTPException(
                    status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="customer_id is required for staff/admin bookings",
                )
            customer = booking_repo.get_customer(
                db, booking_in.customer_id
            )
            if not customer:
                raise HTTPException(
                    status_code=http_status.HTTP_404_NOT_FOUND,
                    detail="Customer not found",
                )
        else:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

        obj_data = booking_in.model_dump(exclude={"customer_id"})
        obj_data["customer_id"] = customer.id
        # A new booking is a pending request. No confirmation, status
        # transitions, pricing formula, or deposit rule is applied.
        obj_data["status"] = INITIAL_BOOKING_STATUS

        try:
            return booking_repo.create(db, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def update(
        self,
        db: Session,
        booking_id: UUID,
        booking_in: BookingUpdate,
        current_user: User,
    ) -> Booking:
        if current_user.role not in MANAGEMENT_ROLES:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

        booking = booking_repo.get(db, booking_id)
        if not booking:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Booking not found",
            )

        obj_data = booking_in.model_dump(exclude_unset=True)
        self._validate_updated_times(booking, obj_data)

        try:
            return booking_repo.update(db, booking, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def update_status(
        self,
        db: Session,
        booking_id: UUID,
        new_status: str,
        current_user: User,
    ) -> Booking:
        if current_user.role not in MANAGEMENT_ROLES:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

        booking = booking_repo.get(db, booking_id)
        if not booking:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Booking not found",
            )

        # Booking status values and transitions are not finalized by the
        # business. Validate shape only; do not enforce an invented list or
        # workflow, including an auto-confirmation transition.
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

        try:
            return booking_repo.update(db, booking, {"status": normalized})
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def _ensure_can_view(
        self, db: Session, current_user: User, booking: Booking
    ) -> None:
        if current_user.role == CUSTOMER_ROLE:
            customer = booking_repo.get_customer_by_user_id(
                db, current_user.id
            )
            if not customer or booking.customer_id != customer.id:
                raise HTTPException(
                    status_code=http_status.HTTP_403_FORBIDDEN,
                    detail="You do not have access to this booking",
                )
        elif current_user.role not in MANAGEMENT_ROLES:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

    @staticmethod
    def _validate_updated_times(booking: Booking, changes: dict) -> None:
        departure_time = changes.get("departure_time", booking.departure_time)
        if "return_time" in changes:
            return_time = changes["return_time"]
        else:
            return_time = booking.return_time
        if departure_time is None or return_time is None:
            return
        try:
            invalid = return_time < departure_time
        except TypeError as exc:
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "departure_time and return_time must use the same "
                    "timezone awareness"
                ),
            ) from exc
        if invalid:
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="return_time must not be earlier than departure_time",
            )

    @staticmethod
    def _integrity_error(exc: IntegrityError) -> HTTPException:
        message = str(exc.orig).lower()
        if (
            "bookings_customer_id_fkey" in message
            or "foreign key" in message
        ):
            return HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Customer not found",
            )
        return HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Booking data conflicts with existing data",
        )


booking_service = BookingService()
