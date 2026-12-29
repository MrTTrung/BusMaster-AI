"""Human confirmation of an AI draft (TASK 17 Phase 2, section F).

This is the only write path of the AI module, and it runs only on an explicit
ADMIN/STAFF request carrying the operator-reviewed values. The model is not
involved here: every condition is re-checked against PostgreSQL.

Guarantees:
- Booking (PENDING) and Trip are written in ONE transaction: both or neither.
- Concurrent or repeated confirmations are serialised with PostgreSQL
  transaction-level advisory locks on the vehicle, the driver and the customer,
  so a double click cannot create two trips (no extra table is needed). The
  vehicle/driver locks are the same ones POST/PUT /trips and PUT /bookings take
  (app.services.trip_guard), so manual and AI writes cannot overlap either.
- After locking, availability is recomputed. The vehicle and driver must still
  be candidates under the TASK 17 rule (status, seats, licence, no overlap).
- The draft must carry a return time, like every trip (trip_guard).
- A second booking for the same customer, departure time and route that is not
  CANCELLED is refused as a duplicate (409).

"""

from __future__ import annotations

from fastapi import HTTPException, status as http_status
from pydantic import ValidationError
from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.customer import Customer
from app.models.driver import Driver
from app.models.trip import Trip
from app.models.vehicle import Vehicle
from app.schemas.ai import AIConfirmRequest, AIConfirmResponse
from app.schemas.booking import BookingCreate
from app.schemas.trip import TripCreate
from app.services.ai.availability import check_availability, ensure_aware
from app.services.booking import INITIAL_BOOKING_STATUS
from app.services.charter_states import NOT_PROCEEDING
from app.services.trip_guard import booking_window, find_conflicts, lock_resources


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail=detail)


def _lock_customer(db: Session, customer_id) -> None:
    # Serialises duplicate-booking checks for one customer. Taken after the
    # shared vehicle/driver locks, always in this order (no deadlock).
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"ai-confirm:customer:{customer_id}"})


def _reasons(excluded: list, resource_id) -> str:
    for item in excluded:
        if item.id == resource_id:
            return "; ".join(item.reasons)
    return "không còn trong danh sách hợp lệ"


def confirm_draft(db: Session, req: AIConfirmRequest) -> AIConfirmResponse:
    departure = ensure_aware(req.departure_time)
    return_time = ensure_aware(req.return_time) if req.return_time else None

    # Reuse the existing request validation (text normalisation, time order).
    try:
        booking_in = BookingCreate(
            customer_id=req.customer_id,
            pickup_address=req.pickup_address,
            destination=req.destination,
            departure_time=departure,
            return_time=return_time,
            passenger_count=req.passenger_count,
            requested_seat_capacity=req.requested_seat_capacity,
            notes=req.notes,
        )
    except ValidationError as exc:
        raise HTTPException(
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()],
        ) from exc
    start, end = booking_window(departure, return_time)

    try:
        lock_resources(db, [req.vehicle_id], [req.driver_id])
        _lock_customer(db, req.customer_id)

        customer = db.get(Customer, req.customer_id)
        if not customer:
            raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="Customer not found")
        vehicle = db.get(Vehicle, req.vehicle_id)
        if not vehicle or not vehicle.is_active:
            raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="Vehicle not found")
        driver = db.get(Driver, req.driver_id)
        if not driver:
            raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="Driver not found")

        duplicate = (
            db.query(Booking.id)
            .filter(
                Booking.customer_id == req.customer_id,
                Booking.departure_time == departure,
                func.lower(func.trim(Booking.pickup_address)) == booking_in.pickup_address.lower(),
                func.lower(func.trim(Booking.destination)) == booking_in.destination.lower(),
                func.upper(Booking.status).notin_(NOT_PROCEEDING),
            )
            .first()
        )
        if duplicate:
            raise _conflict(f"Đơn trùng: khách hàng này đã có đơn cùng giờ đi và lộ trình (booking {duplicate[0]}).")

        required = max(booking_in.passenger_count, booking_in.requested_seat_capacity)
        result = check_availability(db, departure, return_time, required)
        clashes = find_conflicts(db, vehicle_id=req.vehicle_id, driver_id=req.driver_id, start=start, end=end)
        which = f" {'; '.join(clashes)} (giờ Việt Nam)." if clashes else ""
        if req.vehicle_id not in {v.id for v in result.vehicles}:
            raise _conflict(f"Xe {vehicle.license_plate} không còn hợp lệ: {_reasons(result.excluded_vehicles, req.vehicle_id)}.{which}")
        if req.driver_id not in {d.id for d in result.drivers}:
            raise _conflict(f"Tài xế không còn hợp lệ: {_reasons(result.excluded_drivers, req.driver_id)}.{which}")

        booking_data = booking_in.model_dump()
        booking_data["status"] = INITIAL_BOOKING_STATUS
        booking = Booking(**booking_data)
        db.add(booking)
        db.flush()

        try:
            trip_in = TripCreate(
                booking_id=booking.id, vehicle_id=req.vehicle_id, driver_id=req.driver_id, status=req.trip_status
            )
        except ValidationError as exc:
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=[{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()],
            ) from exc
        trip = Trip(**trip_in.model_dump())
        db.add(trip)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _conflict("Không ghi được dữ liệu do xung đột ràng buộc trong cơ sở dữ liệu.") from exc
    except Exception:
        db.rollback()  # releases the advisory locks; nothing was written
        raise

    db.refresh(booking)
    db.refresh(trip)
    return AIConfirmResponse(
        booking_id=booking.id,
        booking_status=booking.status,
        trip_id=trip.id,
        trip_status=trip.status,
        vehicle_id=vehicle.id,
        vehicle_license_plate=vehicle.license_plate,
        driver_id=driver.id,
        driver_name=driver.user.full_name if driver.user else None,
        departure_time=booking.departure_time,
        return_time=booking.return_time,
    )
