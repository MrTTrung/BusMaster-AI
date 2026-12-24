"""Public Shared Ride search (SM-B8) and company settings.

Public data is an allowlist: approved stops; trips that are OPEN, or
IN_PROGRESS while the pickup stop has not been left; route code/name, vehicle
type and seat count, planned times, free seats on the asked segment and the
configured fare. Never: licence plate, driver, customers, internal user ids.
The session is the public company's (get_public_db), so RLS and the tenant
filter keep other companies out.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from sqlalchemy import and_
from sqlalchemy.orm import Session, aliased

from app.models.mobility import RideTrip, RideTripStop, Route, RouteFare, Stop
from app.models.organization import Organization
from app.models.vehicle import Vehicle
from app.services import audit
from app.services.mobility import inventory
from app.services.mobility.common import commit, fail, not_found, now

BUSINESS_TZ = ZoneInfo("Asia/Ho_Chi_Minh")  # D-09


def public_stops(db: Session, search: Optional[str]) -> list[Stop]:
    query = db.query(Stop).filter(Stop.status == "APPROVED")
    if search:
        like = f"%{search.strip().lower()}%"
        from sqlalchemy import func
        query = query.filter(func.lower(Stop.name).like(like) | func.lower(Stop.address).like(like))
    return query.order_by(Stop.name).limit(500).all()


def search_trips(db: Session, from_stop_id: uuid.UUID, to_stop_id: uuid.UUID, on: Optional[date]) -> list[dict]:
    pickup, dropoff = aliased(RideTripStop), aliased(RideTripStop)
    query = (
        db.query(RideTrip, pickup, dropoff, Route.code, Route.name, Vehicle.vehicle_type)
        .join(pickup, and_(pickup.ride_trip_id == RideTrip.id, pickup.stop_id == from_stop_id))
        .join(dropoff, and_(dropoff.ride_trip_id == RideTrip.id, dropoff.stop_id == to_stop_id))
        .join(Route, Route.id == RideTrip.route_id)
        .join(Vehicle, Vehicle.id == RideTrip.vehicle_id)
        .filter(pickup.stop_order < dropoff.stop_order, pickup.allow_pickup.is_(True),
                dropoff.allow_dropoff.is_(True), pickup.departed_at.is_(None),
                RideTrip.status.in_(("OPEN", "IN_PROGRESS")))
    )
    if on is not None:
        start = datetime.combine(on, time.min, tzinfo=BUSINESS_TZ)
        query = query.filter(pickup.planned_time >= start, pickup.planned_time < start + timedelta(days=1))
    else:
        query = query.filter((pickup.planned_time >= now()) | (RideTrip.status == "IN_PROGRESS"))
    approved = {r[0] for r in db.query(Stop.id).filter(Stop.id.in_((from_stop_id, to_stop_id)),
                                                       Stop.status == "APPROVED")}
    if approved != {from_stop_id, to_stop_id}:
        return []
    out = []
    for trip, p, d, route_code, route_name, vehicle_type in query.order_by(pickup.planned_time).limit(100).all():
        fare = db.query(RouteFare.amount_per_seat).filter(
            RouteFare.route_id == trip.route_id, RouteFare.from_stop_id == from_stop_id,
            RouteFare.to_stop_id == to_stop_id, RouteFare.is_active.is_(True)).scalar()
        out.append({
            "ride_trip_id": trip.id, "route_code": route_code, "route_name": route_name, "status": trip.status,
            "vehicle_type": vehicle_type, "seat_capacity": trip.seat_capacity,
            "pickup_stop_id": from_stop_id, "dropoff_stop_id": to_stop_id,
            "pickup_time": p.planned_time, "dropoff_time": d.planned_time,
            "available_seats": len(inventory.free_seats(db, trip.id, trip.seat_capacity, p.stop_order, d.stop_order)),
            "fare_per_seat": fare,
        })
    return out


def get_settings(db: Session, organization_id: uuid.UUID) -> dict:
    org = db.get(Organization, organization_id)
    if org is None:
        raise fail(db, not_found("Organization"))
    return {"ride_customer_cancel_cutoff_minutes": org.ride_customer_cancel_cutoff_minutes}


def update_settings(db: Session, user, organization_id: uuid.UUID, cutoff: Optional[int]) -> dict:
    org = db.query(Organization).filter(Organization.id == organization_id).with_for_update().first()
    if org is None:
        raise fail(db, not_found("Organization"))
    before = {"ride_customer_cancel_cutoff_minutes": org.ride_customer_cancel_cutoff_minutes}
    org.ride_customer_cancel_cutoff_minutes = cutoff
    audit.stage(db, user, "organization.mobility_settings", target_type="organizations", target_id=org.id,
                before=before, after={"ride_customer_cancel_cutoff_minutes": cutoff})
    commit(db)
    return {"ride_customer_cancel_cutoff_minutes": cutoff}
