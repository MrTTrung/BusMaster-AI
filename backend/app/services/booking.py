from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.trip import Trip
from app.models.user import User
from app.services import audit, demo

BOOKING_AUDIT_FIELDS = (
    "customer_id", "pickup_address", "destination", "departure_time", "return_time",
    "passenger_count", "requested_seat_capacity", "quoted_price", "confirmed_price", "status",
)
from app.repositories.booking import booking_repo
from app.schemas.booking import BookingCreate, BookingUpdate
from app.services.trip_guard import (
    NON_OCCUPYING_STATUS,
    booking_window,
    ensure_no_conflict,
    lock_resources,
)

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
        if demo.is_demo(db, current_user.organization_id):
            raise HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail=demo.DEMO_REFUSAL)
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
            audit.stage(
                db, current_user, "booking.create", new_of=Booking,
                after=lambda b: audit.snapshot(b, BOOKING_AUDIT_FIELDS),
            )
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
            if {"departure_time", "return_time"} & obj_data.keys():
                self._ensure_trips_still_fit(db, booking, obj_data)
            audit.stage(
                db, current_user, "booking.update", target=booking,
                before=audit.snapshot(booking, obj_data.keys()),
                after=lambda b, keys=tuple(obj_data.keys()): audit.snapshot(b, keys),
            )
            return booking_repo.update(db, booking, obj_data)
        except IntegrityError as exc:
            db.rollback()
            raise self._integrity_error(exc) from exc
        except Exception:
            db.rollback()  # releases advisory locks taken by the trip guard
            raise

    @staticmethod
    def _ensure_trips_still_fit(db: Session, booking: Booking, changes: dict) -> None:
        """A new time window must not make this booking's trips overlap others."""
        trips = (
            db.query(Trip)
            .filter(Trip.booking_id == booking.id)
            .filter(func.upper(Trip.status) != NON_OCCUPYING_STATUS)
            .all()
        )
        if not trips:
            return
        departure = changes.get("departure_time", booking.departure_time)
        return_time = changes["return_time"] if "return_time" in changes else booking.return_time
        start, end = booking_window(departure, return_time)
        lock_resources(db, [t.vehicle_id for t in trips], [t.driver_id for t in trips])
        own_trip_ids = [t.id for t in trips]
        for trip in trips:
            ensure_no_conflict(
                db,
                vehicle_id=trip.vehicle_id,
                driver_id=trip.driver_id,
                start=start,
                end=end,
                exclude_trip_ids=own_trip_ids,
                # D-03: schedules linked to these trips are not a conflict.
                exclude_schedules_of_trip_ids=own_trip_ids,
            )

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
            # Booking status history (D-16): every status change is audited.
            audit.stage(
                db, current_user, "booking.status_change", target=booking,
                before={"status": booking.status}, after={"status": normalized},
            )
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
