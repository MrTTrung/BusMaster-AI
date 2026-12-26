"""Social feed of real Shared Ride trips (SOC-1, SOC-2, SOC-7).

A post is an existing ride_trip of the session's company (public company for
anonymous visitors, the account's company otherwise); nothing is generated.

Public allowlist per trip: route code/name, planned and recorded stop times
of approved stops, status, vehicle type and seats, the ADMIN-approved vehicle
and driver profile snapshots (SOC-02), seats still free on every segment,
like/comment counts and, while IN_PROGRESS only, the GPS signal state with
the time of the last position. Never: coordinates (they stay behind the Live
Trip API, SM-C2), licence plate (D-13), phone, documents, customers, user ids.

All per-trip data of a page is read with one query per kind (no N+1).
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime
from typing import Iterable, Optional

from sqlalchemy import case, func
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import settings
from app.core.tenancy import current_organization
from app.models.customer import Customer
from app.models.driver import Driver
from app.models.mobility import ACTIVE_BOOKING_STATUSES, RideBooking, RideSeatSegment, RideTrip, RideTripLocation, RideTripStop, Route
from app.models.organization import Organization
from app.models.profile import DriverProfile, VehicleProfile
from app.models.social import Comment, TripLike, TripSave
from app.models.user import User
from app.models.vehicle import Vehicle
from app.services.mobility.common import fail, not_found, now

FEED_STATUSES = ("SCHEDULED", "OPEN", "IN_PROGRESS", "COMPLETED")  # SOC-01: CANCELLED stays out of the feed
MAX_LIMIT = 50


def _base(db: Session):
    return (db.query(RideTrip)
            .options(joinedload(RideTrip.route), joinedload(RideTrip.vehicle),
                     selectinload(RideTrip.stops).joinedload(RideTripStop.stop)))


def _order():
    rank = case((RideTrip.status == "IN_PROGRESS", 0), (RideTrip.status.in_(("OPEN", "SCHEDULED")), 1), else_=2)
    epoch = func.extract("epoch", RideTrip.departure_time)
    # upcoming: soonest first; running and completed: most recent departure first
    return [rank, case((RideTrip.status.in_(("IN_PROGRESS", "COMPLETED")), -epoch), else_=epoch), RideTrip.id]


def _matching(db: Session, statuses: Optional[list[str]], route_id: Optional[uuid.UUID], vehicle_type: Optional[str],
              driver_id: Optional[uuid.UUID] = None):
    wanted = [s for s in (statuses or FEED_STATUSES) if s in FEED_STATUSES] or list(FEED_STATUSES)
    query = db.query(RideTrip.id).filter(RideTrip.status.in_(wanted))
    if route_id is not None:
        query = query.filter(RideTrip.route_id == route_id)
    if driver_id is not None:  # a published driver profile, the only driver id the public ever sees
        query = query.join(DriverProfile, DriverProfile.driver_id == RideTrip.driver_id).filter(
            DriverProfile.id == driver_id, DriverProfile.published.isnot(None))
    if vehicle_type:
        query = query.join(Vehicle, Vehicle.id == RideTrip.vehicle_id).filter(Vehicle.vehicle_type == vehicle_type)
    return query


def sort_keys(db: Session, *, statuses, route_id, vehicle_type, driver_id=None) -> list[tuple]:
    """((rank, time), trip id) of every match, in the order of _order(); used to merge demo companies."""
    rows = _matching(db, statuses, route_id, vehicle_type, driver_id).with_entities(RideTrip.id, RideTrip.status, RideTrip.departure_time)
    rank = {"IN_PROGRESS": 0, "OPEN": 1, "SCHEDULED": 1}
    return [((rank.get(s, 2), -at.timestamp() if s in ("IN_PROGRESS", "COMPLETED") else at.timestamp()), i) for i, s, at in rows]


def feed(db: Session, *, statuses: Optional[list[str]], route_id: Optional[uuid.UUID],
         vehicle_type: Optional[str], driver_id: Optional[uuid.UUID] = None, skip: int, limit: int,
         viewer: Optional[User] = None) -> dict:
    query = _matching(db, statuses, route_id, vehicle_type, driver_id)
    total = query.count()
    limit = max(1, min(limit, MAX_LIMIT))
    ids = [r[0] for r in query.order_by(*_order()).offset(max(0, skip)).limit(limit).all()]
    trips = {t.id: t for t in _base(db).filter(RideTrip.id.in_(ids)).all()} if ids else {}
    items = posts(db, [trips[i] for i in ids if i in trips], viewer)
    return {"items": items, "total": total, "skip": max(0, skip), "limit": limit}


def trip_post(db: Session, trip_id: uuid.UUID, viewer: Optional[User] = None) -> dict:
    """One trip, any status (a shared link to a cancelled trip still answers)."""
    trip = _base(db).filter(RideTrip.id == trip_id).first()
    if trip is None:
        raise fail(db, not_found("Trip"))
    return posts(db, [trip], viewer)[0]


def posts_by_ids(db: Session, ids: list[uuid.UUID], viewer: Optional[User] = None) -> list[dict]:
    """Posts for these trips, in the given order (unknown ids are skipped)."""
    if not ids:
        return []
    trips = {t.id: t for t in _base(db).filter(RideTrip.id.in_(ids)).all()}
    return posts(db, [trips[i] for i in ids if i in trips], viewer)


def filters(db: Session) -> dict:
    routes = (db.query(Route.id, Route.code, Route.name).join(RideTrip, RideTrip.route_id == Route.id)
              .filter(RideTrip.status.in_(FEED_STATUSES)).distinct().order_by(Route.name).all())
    types = (db.query(Vehicle.vehicle_type).join(RideTrip, RideTrip.vehicle_id == Vehicle.id)
             .filter(RideTrip.status.in_(FEED_STATUSES)).distinct().order_by(Vehicle.vehicle_type).all())
    return {"routes": [{"id": r.id, "code": r.code, "name": r.name} for r in routes],
            "vehicle_types": [t[0] for t in types if t[0]]}


# ---- assembling posts ---------------------------------------------------------------
def _counts(db: Session, model, ids: list[uuid.UUID], *extra) -> dict:
    rows = (db.query(model.ride_trip_id, func.count()).filter(model.ride_trip_id.in_(ids), *extra)
            .group_by(model.ride_trip_id).all())
    return dict(rows)


def _max_load(db: Session, ids: list[uuid.UUID]) -> dict:
    rows = (db.query(RideSeatSegment.ride_trip_id, RideSeatSegment.segment_order, func.count())
            .filter(RideSeatSegment.ride_trip_id.in_(ids))
            .group_by(RideSeatSegment.ride_trip_id, RideSeatSegment.segment_order).all())
    out: dict = defaultdict(int)
    for trip_id, _segment, n in rows:
        out[trip_id] = max(out[trip_id], n)
    return out


def _last_positions(db: Session, ids: list[uuid.UUID]) -> dict:
    if not ids:
        return {}
    rows = (db.query(RideTripLocation.ride_trip_id, func.max(RideTripLocation.recorded_at))
            .filter(RideTripLocation.ride_trip_id.in_(ids)).group_by(RideTripLocation.ride_trip_id).all())
    return dict(rows)


def _profiles(db: Session, trips: list[RideTrip]) -> tuple[dict, dict]:
    driver_ids = {t.driver_id for t in trips}
    vehicle_ids = {t.vehicle_id for t in trips}
    drivers = {d.driver_id: d for d, _ in (db.query(DriverProfile, Driver).join(Driver, Driver.id == DriverProfile.driver_id)
                                          .filter(DriverProfile.driver_id.in_(driver_ids), DriverProfile.published.isnot(None),
                                                  Driver.status == "ACTIVE").all())} if driver_ids else {}
    vehicles = {v.vehicle_id: v for v, _ in (db.query(VehicleProfile, Vehicle).join(Vehicle, Vehicle.id == VehicleProfile.vehicle_id)
                                            .filter(VehicleProfile.vehicle_id.in_(vehicle_ids), VehicleProfile.published.isnot(None),
                                                    Vehicle.is_active.is_(True)).all())} if vehicle_ids else {}
    return drivers, vehicles


def _viewer_state(db: Session, viewer: User, ids: list[uuid.UUID]) -> dict:
    liked = {r[0] for r in db.query(TripLike.ride_trip_id).filter(TripLike.user_id == viewer.id, TripLike.ride_trip_id.in_(ids))}
    saved = {r[0] for r in db.query(TripSave.ride_trip_id).filter(TripSave.user_id == viewer.id, TripSave.ride_trip_id.in_(ids))}
    bookings: dict = {}
    customer = db.query(Customer.id).filter(Customer.user_id == viewer.id).first()
    if customer is not None:  # the viewer's own active bookings only
        for b in (db.query(RideBooking.ride_trip_id, RideBooking.id)
                  .filter(RideBooking.customer_id == customer[0], RideBooking.ride_trip_id.in_(ids),
                          RideBooking.status.in_(ACTIVE_BOOKING_STATUSES)).order_by(RideBooking.created_at)):
            bookings.setdefault(b[0], b[1])
    return {i: {"liked": i in liked, "saved": i in saved, "my_booking_id": bookings.get(i)} for i in ids}


def _gps(trip: RideTrip, last: Optional[datetime], current: datetime, demo: bool = False) -> dict:
    # A demo trip is an illustration: it never shows a GPS state, even if a position was sent.
    if trip.status != "IN_PROGRESS" or demo:
        return {"gps_status": None, "last_position_at": None}  # never infer anything from an old position
    if last is None:
        return {"gps_status": "NO_SIGNAL", "last_position_at": None}
    age = (current - last).total_seconds()
    return {"gps_status": "STALE" if age > settings.LOCATION_STALE_SECONDS else "LIVE", "last_position_at": last}


def _stops(trip: RideTrip) -> tuple[list[dict], Optional[int]]:
    stops = sorted(trip.stops, key=lambda s: s.stop_order)
    departed = [s for s in stops if s.departed_at is not None]
    delay = (departed[-1].departed_at - departed[-1].planned_time) if departed and trip.status == "IN_PROGRESS" else None
    out = []
    for s in stops:
        eta = None
        if trip.status == "IN_PROGRESS" and s.arrived_at is None:
            eta = s.planned_time + delay if delay is not None else s.planned_time
        out.append({"stop_order": s.stop_order, "stop_id": s.stop_id, "name": s.stop.name, "address": s.stop.address,
                    "planned_time": s.planned_time, "allow_pickup": s.allow_pickup, "allow_dropoff": s.allow_dropoff,
                    "arrived_at": s.arrived_at, "departed_at": s.departed_at, "eta": eta})
    return out, None if delay is None else round(delay.total_seconds() / 60)


def _booking_hint(trip: RideTrip, stops: list[dict]) -> Optional[dict]:
    """Where /rides can start a search, when seats may still be sold (same rule as SM-B8)."""
    if trip.status not in ("OPEN", "IN_PROGRESS"):
        return None
    pickups = [s for s in stops if s["allow_pickup"] and s["departed_at"] is None]
    if not pickups:
        return None
    first = pickups[0]
    drops = [s for s in stops if s["allow_dropoff"] and s["stop_order"] > first["stop_order"]]
    if not drops:
        return None
    return {"from_stop_id": first["stop_id"], "to_stop_id": drops[-1]["stop_id"], "day": first["planned_time"]}


def posts(db: Session, trips: Iterable[RideTrip], viewer: Optional[User] = None) -> list[dict]:
    trips = list(trips)
    if not trips:
        return []
    ids = [t.id for t in trips]
    org = db.get(Organization, current_organization(db))
    likes = _counts(db, TripLike, ids)
    comments = _counts(db, Comment, ids, Comment.status == "VISIBLE")
    loads = _max_load(db, ids)
    positions = _last_positions(db, [t.id for t in trips if t.status == "IN_PROGRESS"])
    drivers, vehicles = _profiles(db, trips)
    state = _viewer_state(db, viewer, ids) if viewer is not None else {}
    current = now()
    demo = bool(org is not None and org.is_demo)
    operator = {"name": org.name if org else "", "slug": org.code if demo else None, "is_demo": demo}
    out = []
    for t in trips:
        stops, delay = _stops(t)
        dp, vp = drivers.get(t.driver_id), vehicles.get(t.vehicle_id)
        seats_open = t.status in ("OPEN", "IN_PROGRESS")
        out.append({
            "id": t.id, "status": t.status, "departure_time": t.departure_time, "arrival_time": t.arrival_time,
            "actual_start": t.actual_start, "actual_end": t.actual_end,
            "operator": operator,
            "route": {"id": t.route.id, "code": t.route.code, "name": t.route.name},
            "vehicle": {"vehicle_type": t.vehicle.vehicle_type, "seat_capacity": t.seat_capacity,
                        "profile_id": vp.id if vp else None,
                        "headline": (vp.published or {}).get("headline") if vp else None},
            "driver": None if dp is None else {"profile_id": dp.id, "display_name": (dp.published or {}).get("display_name") or ""},
            "stops": stops, "delay_minutes": delay,
            "seats_available": max(0, t.seat_capacity - loads.get(t.id, 0)) if seats_open else None,
            "booking_hint": _booking_hint(t, stops),
            **_gps(t, positions.get(t.id), current, demo),
            "like_count": likes.get(t.id, 0), "comment_count": comments.get(t.id, 0),
            "viewer": state.get(t.id),
        })
    return out
