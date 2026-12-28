"""Response builders for Shared Ride objects (no PII beyond each role's need)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.mobility import RideBooking, RideGuestBooking, RideTrip, Route
from app.models.vehicle import Vehicle
from app.services.mobility import inventory


def route_view(route: Route) -> dict:
    return {
        "id": route.id, "branch_id": route.branch_id, "code": route.code, "name": route.name,
        "is_active": route.is_active, "created_at": route.created_at, "updated_at": route.updated_at,
        "stops": [
            {"stop_id": s.stop_id, "stop_order": s.stop_order, "minutes_from_start": s.minutes_from_start,
             "allow_pickup": s.allow_pickup, "allow_dropoff": s.allow_dropoff,
             "stop_code": s.stop.code, "stop_name": s.stop.name, "stop_status": s.stop.status}
            for s in route.stops
        ],
    }


def trip_view(db: Session, trip: RideTrip) -> dict:
    vehicle = db.get(Vehicle, trip.vehicle_id)
    return {
        "id": trip.id, "branch_id": trip.branch_id, "route_id": trip.route_id,
        "route_code": trip.route.code, "route_name": trip.route.name,
        "vehicle_id": trip.vehicle_id, "vehicle_plate": vehicle.license_plate if vehicle else "",
        "driver_id": trip.driver_id, "departure_time": trip.departure_time, "arrival_time": trip.arrival_time,
        "seat_capacity": trip.seat_capacity, "status": trip.status, "actual_start": trip.actual_start,
        "actual_end": trip.actual_end, "cancel_reason": trip.cancel_reason,
        "booked_seats_max": inventory.max_load(db, trip.id),
        "stops": [
            {"stop_id": s.stop_id, "stop_order": s.stop_order, "planned_time": s.planned_time,
             "allow_pickup": s.allow_pickup, "allow_dropoff": s.allow_dropoff, "arrived_at": s.arrived_at,
             "departed_at": s.departed_at, "stop_code": s.stop.code, "stop_name": s.stop.name}
            for s in trip.stops
        ],
    }


def _guests(db: Session, bookings: list[RideBooking]) -> dict:
    """Booking id -> code and contact of the guest passenger. Guest bookings have no booked_by."""
    ids = [b.id for b in bookings if b.booked_by is None]
    if not ids:
        return {}
    rows = (db.query(RideGuestBooking, Customer)
            .join(RideBooking, RideBooking.id == RideGuestBooking.booking_id)
            .join(Customer, Customer.id == RideBooking.customer_id)
            .filter(RideGuestBooking.booking_id.in_(ids)))
    return {g.booking_id: {"booking_code": g.booking_code, "full_name": c.full_name, "phone": c.phone,
                           "email": c.email, "note": c.notes} for g, c in rows}


def booking_views(db: Session, bookings: list[RideBooking], *, guest_contact: bool = False) -> list[dict]:
    """``guest_contact``: only for ADMIN/STAFF; a driver never gets contact data (P-08)."""
    guests = _guests(db, bookings) if guest_contact else {}
    seats = inventory.seat_numbers(db, [b.id for b in bookings])
    out = []
    for b in bookings:
        by_order = {s.stop_order: s for s in b.trip.stops}
        pickup, dropoff = by_order[b.pickup_order], by_order[b.dropoff_order]
        out.append({
            "id": b.id, "ride_trip_id": b.ride_trip_id, "customer_id": b.customer_id,
            "pickup_stop_id": pickup.stop_id, "dropoff_stop_id": dropoff.stop_id,
            "pickup_name": pickup.stop.name, "dropoff_name": dropoff.stop.name,
            "pickup_time": pickup.planned_time, "dropoff_time": dropoff.planned_time,
            "seats": b.seats, "seat_numbers": seats.get(b.id, []), "fare_per_seat": b.fare_per_seat,
            "total_amount": b.total_amount, "status": b.status, "trip_status": b.trip.status,
            "cancel_reason": b.cancel_reason, "cancelled_at": b.cancelled_at, "boarded_at": b.boarded_at,
            "alighted_at": b.alighted_at, "created_at": b.created_at, "guest": guests.get(b.id),
        })
    return out
