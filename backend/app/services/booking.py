from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.trip import Trip
from app.models.user import User
from app.services import audit, charter_states, demo

BOOKING_AUDIT_FIELDS = (
    "customer_id", "pickup_address", "destination", "departure_time", "return_time",
    "passenger_count", "requested_seat_capacity", "quoted_price", "confirmed_price", "status",
)
from app.repositories.booking import booking_repo
from app.schemas.booking import BookingCreate, BookingStatusUpdate, BookingUpdate
from app.services.trip_guard import (
    END_IN_USE,
    END_NOT_AFTER_START,
    LOCK_ATTEMPTS,
    NON_OCCUPYING_STATUS,
    booking_window,
    changed_meanwhile,
    ensure_no_conflict,
    lock_resources,
)

INITIAL_BOOKING_STATUS = charter_states.PENDING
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

        try:
            if {"departure_time", "return_time"} & obj_data.keys():
                # Checked against the locked row: two operators may change the
                # start and the end at once. Other edits do not re-check the
                # times, so an old row without a valid end stays editable.
                trips = self._lock_with_trips(db, booking)
                self._validate_updated_times(booking, obj_data)
                self._ensure_trips_still_fit(db, booking, trips, obj_data)
            if {"quoted_price", "confirmed_price"} & obj_data.keys():
                # Same row lock as update_status, taken after the advisory locks.
                charter_states.lock_booking(db, booking.id)
                charter_states.ensure_price_kept(booking, obj_data)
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
    def _lock_with_trips(db: Session, booking: Booking) -> list[Trip]:
        """Lock the booking and the vehicles/drivers of its trips; return those trips.

        The lock order is vehicle/driver, then booking (charter_states), but the
        trips are only certain once the booking is locked: every writer that
        adds or reassigns a trip locks its booking too. So they are read again
        under the lock, and a trip on another vehicle or driver starts it over.
        """
        booking_id = booking.id

        def live_trips() -> list[Trip]:
            return (
                db.query(Trip)
                .filter(Trip.booking_id == booking_id)
                .filter(func.upper(Trip.status) != NON_OCCUPYING_STATUS)
                .populate_existing().all()
            )

        for _ in range(LOCK_ATTEMPTS):
            before = live_trips()
            vehicles, drivers = {t.vehicle_id for t in before}, {t.driver_id for t in before}
            lock_resources(db, vehicles, drivers)
            charter_states.lock_booking(db, booking_id)
            trips = live_trips()
            if all(t.vehicle_id in vehicles and t.driver_id in drivers for t in trips):
                return trips
            db.rollback()
        raise changed_meanwhile()

    @staticmethod
    def _ensure_trips_still_fit(db: Session, booking: Booking, trips: list[Trip], changes: dict) -> None:
        """A new time window must not make this booking's trips overlap others."""
        if not trips:
            return
        departure = changes.get("departure_time", booking.departure_time)
        return_time = changes["return_time"] if "return_time" in changes else booking.return_time
        if return_time is None and booking.return_time is not None:
            raise charter_states.conflict(END_IN_USE)
        start, end = booking_window(departure, return_time)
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
        change: BookingStatusUpdate,
        current_user: User,
    ) -> tuple[Booking, list[str]]:
        """Move a booking along the D-10 state machine. Returns (booking, warnings)."""
        self._ensure_can_manage(current_user)
        try:
            # Row lock: two operators cannot both act on the same old status,
            # and no trip can be created while the booking is being closed.
            booking = charter_states.lock_booking(db, booking_id)
            if not booking:
                raise HTTPException(
                    status_code=http_status.HTTP_404_NOT_FOUND,
                    detail="Booking not found",
                )
            target = change.status
            prices = {
                name: getattr(change, name)
                for name in ("quoted_price", "confirmed_price")
                if getattr(change, name) is not None
            }
            facts = charter_states.load_facts(db, booking.id)
            charter_states.ensure_transition(
                current=booking.status, target=target, user=current_user, facts=facts,
                quoted_price=prices.get("quoted_price", booking.quoted_price),
                confirmed_price=prices.get("confirmed_price", booking.confirmed_price),
                customer_agreed=change.customer_agreed, reason=change.reason,
            )
            fields = ("status", *prices)
            details: dict = {}
            if change.reason:
                details["reason"] = change.reason
            if target == charter_states.CONFIRMED:
                # The actor of this audit row is who recorded the agreement.
                details["customer_agreed"] = True
                details["agreed_price"] = prices.get("confirmed_price", booking.confirmed_price)
                if booking.departure_time <= datetime.now(timezone.utc):
                    details["recorded_after_departure"] = True
            if target == charter_states.COMPLETED:
                details["completed_trip_ids"] = [t.id for t in facts.live_trips]
            if target in charter_states.NOT_PROCEEDING and facts.collected > 0:
                details["collected_not_refunded"] = facts.collected
            # Booking status history (D-16): who, old/new status, reason, when.
            audit.stage(
                db, current_user, "booking.status_change", target=booking,
                before=audit.snapshot(booking, fields), after={"status": target, **prices}, **details,
            )
            return (
                booking_repo.update(db, booking, {"status": target, **prices}),
                charter_states.payment_warnings(target, facts),
            )
        except IntegrityError as exc:
            db.rollback()
            raise self._integrity_error(exc) from exc
        except Exception:
            db.rollback()  # releases the row lock
            raise

    def transitions(self, db: Session, booking_id: UUID, current_user: User) -> dict:
        """What the status dialog may offer this user for this booking. Read-only."""
        self._ensure_can_manage(current_user)
        booking = self.get(db, booking_id, current_user)
        facts = charter_states.load_facts(db, booking.id)
        return {
            "booking_id": booking.id,
            "status": booking.status,
            "is_final": charter_states.canonical(booking.status) in charter_states.FINAL_STATUSES,
            "options": [
                {
                    "status": target,
                    "blocker": charter_states.data_blocker(target, facts),
                    "requires_reason": target in charter_states.REASON_REQUIRED,
                    "requires_customer_agreement": target == charter_states.CONFIRMED,
                    "requires_price": {
                        charter_states.QUOTED: "quoted_price",
                        charter_states.CONFIRMED: "confirmed_price",
                    }.get(target),
                    "warnings": charter_states.payment_warnings(target, facts),
                }
                for target in charter_states.permitted_targets(booking.status, current_user.role)
            ],
        }

    @staticmethod
    def _ensure_can_manage(current_user: User) -> None:
        if current_user.role not in MANAGEMENT_ROLES:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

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
            invalid = return_time <= departure_time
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
                detail=END_NOT_AFTER_START,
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
