"""Vehicle running costs (ERP-1, decision Q-03: record costs, no ledger).

- ADMIN/STAFF record fuel, toll and other costs of a vehicle; optional link
  to the Charter trip or Shared Ride trip of that same vehicle.
- A row is never edited or deleted. ADMIN voids a wrong row with a reason
  (assumption ERP-Q1); voided rows stay listed and leave every total.
- The summary adds maintenance.cost (by start_date) to the recorded costs.
- Vehicles are company-wide (Charter tables have no branch yet, SM-H1), so
  costs are company-wide too.
Amounts are VND as entered; no tax or accounting treatment (Q-03).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.maintenance import Maintenance
from app.models.mobility import RideTrip
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle
from app.models.vehicle_cost import VehicleCost
from app.services import audit

BUSINESS_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
FIELDS = ("vehicle_id", "category", "amount", "incurred_on", "liters", "odometer", "charter_trip_id", "ride_trip_id", "note", "status")
ZERO = Decimal("0.00")  # same scale as Numeric(12, 2)


def today() -> date:
    return datetime.now(BUSINESS_TZ).date()


def _error(db: Session, code: int, detail: str) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=code, detail=detail)


def view(db: Session, c: VehicleCost) -> dict:
    vehicle = db.get(Vehicle, c.vehicle_id)
    recorder = db.get(User, c.recorded_by)
    return {
        "id": c.id, "vehicle_id": c.vehicle_id, "vehicle_plate": vehicle.license_plate if vehicle else "",
        "category": c.category, "amount": c.amount, "incurred_on": c.incurred_on, "liters": c.liters,
        "odometer": c.odometer, "charter_trip_id": c.charter_trip_id, "ride_trip_id": c.ride_trip_id, "note": c.note,
        "status": c.status, "void_reason": c.void_reason, "recorded_by_name": (recorder.full_name if recorder else "") or "",
        "created_at": c.created_at,
    }


def create(db: Session, user: User, data: dict) -> VehicleCost:
    if db.query(Vehicle.id).filter(Vehicle.id == data["vehicle_id"]).first() is None:
        raise _error(db, status.HTTP_404_NOT_FOUND, "Vehicle not found")
    if data["incurred_on"] > today():
        raise _error(db, status.HTTP_422_UNPROCESSABLE_ENTITY, "incurred_on cannot be in the future")
    for column, model in (("charter_trip_id", Trip), ("ride_trip_id", RideTrip)):
        if data.get(column):
            trip = db.query(model.vehicle_id).filter(model.id == data[column]).first()
            if trip is None:
                raise _error(db, status.HTTP_404_NOT_FOUND, "Trip not found")
            if trip[0] != data["vehicle_id"]:
                raise _error(db, status.HTTP_422_UNPROCESSABLE_ENTITY, "The trip was not run by this vehicle")
    cost = VehicleCost(**data, status="RECORDED", recorded_by=user.id)
    db.add(cost)
    audit.stage(db, user, "vehicle_cost.create", new_of=VehicleCost, after=lambda c: audit.snapshot(c, FIELDS))
    db.commit()
    db.refresh(cost)
    return cost


def void(db: Session, user: User, cost_id: uuid.UUID, reason: str) -> VehicleCost:
    cost = db.query(VehicleCost).filter(VehicleCost.id == cost_id).with_for_update().first()
    if cost is None:
        raise _error(db, status.HTTP_404_NOT_FOUND, "Cost not found")
    if cost.status == "VOIDED":
        raise _error(db, status.HTTP_409_CONFLICT, "Cost is already voided")
    cost.status, cost.void_reason, cost.voided_by, cost.voided_at = "VOIDED", reason, user.id, datetime.now(timezone.utc)
    audit.stage(db, user, "vehicle_cost.void", target=cost, before={"status": "RECORDED"}, after={"status": "VOIDED", "reason": reason})
    db.commit()
    db.refresh(cost)
    return cost


def _filtered(db: Session, vehicle_id, category, date_from, date_to, include_voided: bool):
    query = db.query(VehicleCost)
    if vehicle_id:
        query = query.filter(VehicleCost.vehicle_id == vehicle_id)
    if category:
        query = query.filter(VehicleCost.category == category)
    if date_from:
        query = query.filter(VehicleCost.incurred_on >= date_from)
    if date_to:
        query = query.filter(VehicleCost.incurred_on <= date_to)
    if not include_voided:
        query = query.filter(VehicleCost.status == "RECORDED")
    return query


def list_costs(db: Session, *, vehicle_id: Optional[uuid.UUID], category: Optional[str], date_from: Optional[date],
               date_to: Optional[date], include_voided: bool, skip: int, limit: int) -> dict:
    if date_from and date_to and date_from > date_to:
        raise _error(db, status.HTTP_422_UNPROCESSABLE_ENTITY, "date_from must not be after date_to")
    query = _filtered(db, vehicle_id, category, date_from, date_to, include_voided)
    total = query.count()
    items = query.order_by(VehicleCost.incurred_on.desc(), VehicleCost.created_at.desc()).offset(skip).limit(limit).all()
    return {"items": [view(db, c) for c in items], "total": total, "skip": skip, "limit": limit}


def summary(db: Session, *, vehicle_id: Optional[uuid.UUID], date_from: date, date_to: date) -> list[dict]:
    if date_from > date_to:
        raise _error(db, status.HTTP_422_UNPROCESSABLE_ENTITY, "date_from must not be after date_to")
    costs = (_filtered(db, vehicle_id, None, date_from, date_to, False)
             .with_entities(VehicleCost.vehicle_id, VehicleCost.category, func.sum(VehicleCost.amount),
                            func.coalesce(func.sum(VehicleCost.liters), 0))
             .group_by(VehicleCost.vehicle_id, VehicleCost.category).all())
    maint = db.query(Maintenance.vehicle_id, func.sum(Maintenance.cost)).filter(
        Maintenance.cost.isnot(None), Maintenance.start_date >= date_from, Maintenance.start_date <= date_to)
    if vehicle_id:
        maint = maint.filter(Maintenance.vehicle_id == vehicle_id)
    rows: dict[uuid.UUID, dict] = {}

    def row(vid):
        return rows.setdefault(vid, {"fuel": ZERO, "toll": ZERO, "other": ZERO, "maintenance": ZERO, "fuel_liters": ZERO})

    for vid, category, amount, liters in costs:
        r = row(vid)
        r[category.lower()] += amount or ZERO
        if category == "FUEL":
            r["fuel_liters"] += Decimal(liters or 0)
    for vid, amount in maint.group_by(Maintenance.vehicle_id).all():
        row(vid)["maintenance"] += amount or ZERO
    plates = dict(db.query(Vehicle.id, Vehicle.license_plate).filter(Vehicle.id.in_(list(rows))).all()) if rows else {}
    out = [{"vehicle_id": vid, "vehicle_plate": plates.get(vid, ""), **r,
            "total": r["fuel"] + r["toll"] + r["other"] + r["maintenance"]} for vid, r in rows.items()]
    return sorted(out, key=lambda r: (-r["total"], r["vehicle_plate"]))
