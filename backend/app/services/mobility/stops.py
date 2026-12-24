"""Approved stops (SM-B1). Pickup and drop-off happen only at APPROVED stops.

- ADMIN and STAFF (own branch) create stops; a new stop is PENDING_APPROVAL.
- Only ADMIN approves or deactivates (SM-Q5: ADMIN assumed until decided).
- STAFF may edit a stop only while it waits for approval; ADMIN may edit any.
- A stop used by a trip that is still to run cannot be deactivated.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.branch_scope import apply_branch_filter, branch_for_new_row, require_branch
from app.models.mobility import RideTrip, RideTripStop, Stop
from app.models.user import User
from app.schemas.mobility import StopCreate, StopUpdate
from app.services import audit
from app.schemas.mobility import APPROVAL_BASIS_FIELDS
from app.services.mobility.common import active_branch, commit, conflict, fail, not_found, now, unprocessable

STOP_FIELDS = ("code", "name", "address", "lat", "lng", "status", "branch_id")
UPCOMING_TRIP_STATUSES = ("SCHEDULED", "OPEN", "IN_PROGRESS")


def get_stop(db: Session, user: User, stop_id: uuid.UUID, *, lock: bool = False) -> Stop:
    query = db.query(Stop).filter(Stop.id == stop_id)
    stop = (query.with_for_update() if lock else query).first()
    if stop is None:
        raise fail(db, not_found("Stop"))
    require_branch(user, stop.branch_id, not_found="Stop not found")
    return stop


def list_stops(db: Session, user: User, *, status: Optional[str], branch_id: Optional[uuid.UUID],
               search: Optional[str], skip: int, limit: int) -> dict:
    query = apply_branch_filter(db.query(Stop), Stop.branch_id, user)
    if status:
        query = query.filter(Stop.status == status.upper())
    if branch_id:
        query = query.filter(Stop.branch_id == branch_id)
    if search:
        like = f"%{search.strip().lower()}%"
        query = query.filter(func.lower(Stop.name).like(like) | func.lower(Stop.code).like(like))
    total = query.count()
    items = query.order_by(Stop.code).offset(skip).limit(limit).all()
    return {"items": items, "total": total, "skip": skip, "limit": limit}


def create_stop(db: Session, user: User, data: StopCreate) -> Stop:
    if (data.lat is None) != (data.lng is None):
        raise fail(db, conflict("lat and lng must be given together"))
    branch_id = branch_for_new_row(user, data.branch_id)
    active_branch(db, branch_id)
    stop = Stop(id=uuid.uuid4(), branch_id=branch_id, code=data.code, name=data.name, address=data.address,
                lat=data.lat, lng=data.lng, status="PENDING_APPROVAL")
    db.add(stop)
    audit.stage(db, user, "stop.create", target=stop, after=lambda s: audit.snapshot(s, STOP_FIELDS))
    commit(db, "A stop with this code already exists")
    db.refresh(stop)
    return stop


def update_stop(db: Session, user: User, stop_id: uuid.UUID, data: StopUpdate) -> Stop:
    changes = data.model_dump(exclude_unset=True)
    stop = get_stop(db, user, stop_id, lock=True)
    if user.role != "ADMIN" and stop.status != "PENDING_APPROVAL":
        raise fail(db, conflict("Only ADMIN can change a stop after approval"))
    for key in ("name", "address"):
        if key in changes and changes[key] is None:
            raise fail(db, conflict(f"{key} cannot be null"))
    lat = changes.get("lat", stop.lat)
    lng = changes.get("lng", stop.lng)
    if (lat is None) != (lng is None):
        raise fail(db, conflict("lat and lng must be given together"))
    before = audit.snapshot(stop, changes.keys())
    for key, value in changes.items():
        setattr(stop, key, value)
    stop.updated_at = func.now()
    audit.stage(db, user, "stop.update", target=stop, before=before,
                after=lambda s, keys=tuple(changes): audit.snapshot(s, keys))
    commit(db)
    db.refresh(stop)
    return stop


def _approval_basis(db: Session, basis: Optional[dict]) -> dict:
    """SM-K-Q1: authority and reference are required; the document date cannot be in the future."""
    # text is already stripped by the schema (str_strip_whitespace); blank -> None
    clean = {f: (basis or {}).get(f) or None for f in APPROVAL_BASIS_FIELDS}
    if not clean["approval_authority"] or not clean["approval_reference"]:
        raise fail(db, unprocessable("approval_authority and approval_reference are required to approve a stop"))
    doc_date = clean["approval_document_date"]
    if doc_date is not None and doc_date > datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date():
        raise fail(db, unprocessable("approval_document_date cannot be in the future"))
    return clean


def set_stop_status(db: Session, user: User, stop_id: uuid.UUID, status: str, basis: Optional[dict] = None) -> Stop:
    stop = get_stop(db, user, stop_id, lock=True)
    if stop.status == status:
        return stop
    clean = _approval_basis(db, basis) if status == "APPROVED" else None
    if status == "INACTIVE":
        in_use = (
            db.query(RideTrip.id)
            .join(RideTripStop, RideTripStop.ride_trip_id == RideTrip.id)
            .filter(RideTripStop.stop_id == stop.id, RideTrip.status.in_(UPCOMING_TRIP_STATUSES))
            .first()
        )
        if in_use:
            raise fail(db, conflict("The stop is used by a trip that has not finished"))
    before = {"status": stop.status}
    stop.status = status
    if clean is not None:
        stop.approved_by = user.id
        stop.approved_at = now()
        for f, v in clean.items():
            setattr(stop, f, v)
    stop.updated_at = func.now()
    audit.stage(db, user, "stop.approve" if status == "APPROVED" else "stop.deactivate",
                target=stop, before=before, after={"status": status, **(clean or {})})
    commit(db)
    db.refresh(stop)
    return stop
