"""Routes, their ordered stops (SM-B2) and per-segment fares (SM-B3).

Route rules:
- at least two stops, each APPROVED and in the route's branch, no repeats;
- minutes_from_start starts at 0 and strictly increases along the route;
- the first stop allows pickup, the last allows drop-off;
- the stop list can be replaced only while no trip has been created on it
  (trips keep their own copy, but the history should match the route).

Fares (SM-Q1, D-06 open): the system never computes a price. ADMIN enters a
price per seat for a (pickup, drop-off) pair that follows the route's order.
"""

from __future__ import annotations

import uuid
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.core.branch_scope import apply_branch_filter, branch_for_new_row, require_branch
from app.models.mobility import RideTrip, Route, RouteFare, RouteStop, Stop
from app.models.user import User
from app.schemas.mobility import FareIn, RouteCreate, RouteStopIn, RouteUpdate
from app.services import audit
from app.services.mobility.common import active_branch, commit, conflict, fail, not_found, unprocessable


def get_route(db: Session, user: User, route_id: uuid.UUID, *, lock: bool = False) -> Route:
    query = db.query(Route).options(selectinload(Route.stops).selectinload(RouteStop.stop)).filter(Route.id == route_id)
    route = (query.with_for_update(of=Route) if lock else query).first()
    if route is None:
        raise fail(db, not_found("Route"))
    require_branch(user, route.branch_id, not_found="Route not found")
    return route


def list_routes(db: Session, user: User, *, is_active: Optional[bool], search: Optional[str],
                skip: int, limit: int) -> dict:
    query = apply_branch_filter(db.query(Route), Route.branch_id, user)
    if is_active is not None:
        query = query.filter(Route.is_active.is_(is_active))
    if search:
        like = f"%{search.strip().lower()}%"
        query = query.filter(func.lower(Route.name).like(like) | func.lower(Route.code).like(like))
    total = query.count()
    items = (query.options(selectinload(Route.stops).selectinload(RouteStop.stop))
             .order_by(Route.code).offset(skip).limit(limit).all())
    return {"items": items, "total": total, "skip": skip, "limit": limit}


def _validated_stops(db: Session, branch_id: uuid.UUID, items: list[RouteStopIn]) -> list[RouteStop]:
    ids = [i.stop_id for i in items]
    if len(set(ids)) != len(ids):
        raise fail(db, unprocessable("A stop appears twice on the route"))
    minutes = [i.minutes_from_start for i in items]
    if minutes[0] != 0 or any(b <= a for a, b in zip(minutes, minutes[1:])):
        raise fail(db, unprocessable("minutes_from_start must start at 0 and strictly increase"))
    if not items[0].allow_pickup or not items[-1].allow_dropoff:
        raise fail(db, unprocessable("The first stop must allow pickup and the last must allow drop-off"))
    stops = {s.id: s for s in db.query(Stop).filter(Stop.id.in_(ids)).all()}
    for stop_id in ids:
        stop = stops.get(stop_id)
        if stop is None or stop.branch_id != branch_id:
            raise fail(db, unprocessable(f"Stop {stop_id} is not a stop of this branch"))
        if stop.status != "APPROVED":
            raise fail(db, conflict(f"Stop {stop.code} is not approved"))
    return [
        RouteStop(id=uuid.uuid4(), stop_id=i.stop_id, stop_order=n, minutes_from_start=i.minutes_from_start,
                  allow_pickup=i.allow_pickup, allow_dropoff=i.allow_dropoff)
        for n, i in enumerate(items)
    ]


def _stops_snapshot(route: Route) -> list[dict]:
    return [{"stop_id": str(s.stop_id), "order": s.stop_order, "minutes": s.minutes_from_start,
             "pickup": s.allow_pickup, "dropoff": s.allow_dropoff} for s in route.stops]


def create_route(db: Session, user: User, data: RouteCreate) -> Route:
    branch_id = branch_for_new_row(user, data.branch_id)
    active_branch(db, branch_id)
    route = Route(id=uuid.uuid4(), branch_id=branch_id, code=data.code, name=data.name, is_active=True)
    route.stops = _validated_stops(db, branch_id, data.stops)
    db.add(route)
    audit.stage(db, user, "route.create", target=route,
                after=lambda r: {**audit.snapshot(r, ("code", "name", "branch_id")), "stops": _stops_snapshot(r)})
    commit(db, "A route with this code already exists")
    return get_route(db, user, route.id)


def update_route(db: Session, user: User, route_id: uuid.UUID, data: RouteUpdate) -> Route:
    changes = data.model_dump(exclude_unset=True)
    if any(v is None for v in changes.values()):
        raise fail(db, unprocessable("Fields cannot be null"))
    route = get_route(db, user, route_id, lock=True)
    before = audit.snapshot(route, changes.keys())
    for key, value in changes.items():
        setattr(route, key, value)
    route.updated_at = func.now()
    audit.stage(db, user, "route.update", target=route, before=before, after=dict(changes))
    commit(db)
    return get_route(db, user, route_id)


def replace_route_stops(db: Session, user: User, route_id: uuid.UUID, items: list[RouteStopIn]) -> Route:
    route = get_route(db, user, route_id, lock=True)
    if db.query(RideTrip.id).filter(RideTrip.route_id == route.id).first():
        raise fail(db, conflict("The route already has trips; create a new route instead"))
    before = _stops_snapshot(route)
    new_stops = _validated_stops(db, route.branch_id, items)
    route.stops.clear()
    db.flush()  # free the (route_id, stop_order) keys before inserting the new list
    route.stops.extend(new_stops)
    kept = {s.stop_id for s in new_stops}
    db.query(RouteFare).filter(RouteFare.route_id == route.id,
                               (RouteFare.from_stop_id.notin_(kept)) | (RouteFare.to_stop_id.notin_(kept))
                               ).delete(synchronize_session=False)
    route.updated_at = func.now()
    audit.stage(db, user, "route.stops_replace", target=route, before={"stops": before},
                after=lambda r: {"stops": _stops_snapshot(r)})
    commit(db)
    return get_route(db, user, route_id)


# ---- fares --------------------------------------------------------------------
def list_fares(db: Session, user: User, route_id: uuid.UUID) -> list[RouteFare]:
    route = get_route(db, user, route_id)
    return db.query(RouteFare).filter(RouteFare.route_id == route.id).order_by(RouteFare.created_at).all()


def replace_fares(db: Session, user: User, route_id: uuid.UUID, fares: list[FareIn]) -> list[RouteFare]:
    """Upsert the given pairs; pairs not sent are left as they are."""
    route = get_route(db, user, route_id, lock=True)
    order = {s.stop_id: s.stop_order for s in route.stops}
    seen = set()
    for fare in fares:
        pair = (fare.from_stop_id, fare.to_stop_id)
        if pair in seen:
            raise fail(db, unprocessable("A stop pair appears twice"))
        seen.add(pair)
        if fare.from_stop_id not in order or fare.to_stop_id not in order:
            raise fail(db, unprocessable("Both stops must be on the route"))
        if order[fare.from_stop_id] >= order[fare.to_stop_id]:
            raise fail(db, unprocessable("The drop-off stop must come after the pickup stop"))
    existing = {(f.from_stop_id, f.to_stop_id): f
                for f in db.query(RouteFare).filter(RouteFare.route_id == route.id).with_for_update().all()}
    before, after = [], []
    for fare in fares:
        row = existing.get((fare.from_stop_id, fare.to_stop_id))
        if row is None:
            row = RouteFare(id=uuid.uuid4(), route_id=route.id, from_stop_id=fare.from_stop_id,
                            to_stop_id=fare.to_stop_id, amount_per_seat=fare.amount_per_seat,
                            is_active=fare.is_active)
            db.add(row)
        else:
            if row.amount_per_seat == fare.amount_per_seat and row.is_active == fare.is_active:
                continue
            before.append({"from": str(row.from_stop_id), "to": str(row.to_stop_id),
                           "amount": str(row.amount_per_seat), "active": row.is_active})
            row.amount_per_seat = fare.amount_per_seat
            row.is_active = fare.is_active
            row.updated_at = func.now()
        after.append({"from": str(fare.from_stop_id), "to": str(fare.to_stop_id),
                      "amount": str(fare.amount_per_seat), "active": fare.is_active})
    if after:
        audit.stage(db, user, "route.fares_update", target=route, before={"fares": before}, after={"fares": after})
    commit(db)
    return list_fares(db, user, route_id)
