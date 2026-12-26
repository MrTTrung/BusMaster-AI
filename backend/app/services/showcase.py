"""Public showcase of approved vehicles and drivers (Smart Mobility SM-E1).

Reads only the ADMIN-approved snapshot (profiles.published) of active
vehicles and ACTIVE drivers of the public company, plus vehicle facts that
are not sensitive (type, seats, brand, model, year). Ratings count VISIBLE
reviews only. Nothing else leaves this module.
"""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.tenancy import current_organization
from app.models.driver import Driver
from app.models.organization import Organization
from app.models.profile import DriverProfile, VehicleProfile
from app.models.user import User
from app.models.vehicle import Vehicle
from app.services import reviews
from app.services.social import demo_dataset


def _is_demo(db: Session) -> bool:
    org = db.get(Organization, current_organization(db))
    return bool(org is not None and org.is_demo)


def _faces(db: Session, drivers: list[Driver]) -> dict:
    """Demo marks per driver id: a real company's driver gets none."""
    if not drivers or not _is_demo(db):
        return {}
    emails = dict(db.query(User.id, User.email).filter(User.id.in_([d.user_id for d in drivers])).all())
    return {d.id: {"is_demo": True, "avatar": demo_dataset.avatar(emails[d.user_id])
                   if demo_dataset.is_fictional(emails.get(d.user_id, "")) else None} for d in drivers}


def _vehicle_rows(db: Session):
    return (db.query(VehicleProfile, Vehicle).join(Vehicle, Vehicle.id == VehicleProfile.vehicle_id)
            .filter(VehicleProfile.published.isnot(None), Vehicle.is_active.is_(True)))


def _vehicle(profile: VehicleProfile, vehicle: Vehicle, rating) -> dict:
    p = profile.published
    return {
        "id": profile.id, "headline": p.get("headline") or "", "description": p.get("description"),
        "amenities": p.get("amenities") or [], "vehicle_type": vehicle.vehicle_type,
        "seat_capacity": vehicle.seat_capacity, "brand": vehicle.brand, "model": vehicle.model,
        "manufacture_year": vehicle.manufacture_year, "rating_avg": rating[0] if rating else None,
        "rating_count": rating[1] if rating else 0, "published_at": profile.published_at,
    }


def vehicles(db: Session, *, seats_min: Optional[int], vehicle_type: Optional[str], q: Optional[str]) -> list[dict]:
    query = _vehicle_rows(db)
    if seats_min:
        query = query.filter(Vehicle.seat_capacity >= seats_min)
    if vehicle_type:
        query = query.filter(Vehicle.vehicle_type == vehicle_type)
    rows = query.order_by(Vehicle.seat_capacity, VehicleProfile.published_at.desc()).limit(200).all()
    if q:
        needle = q.strip().lower()
        rows = [(p, v) for p, v in rows if needle in " ".join(
            [p.published.get("headline") or "", p.published.get("description") or "", *(p.published.get("amenities") or []),
             v.vehicle_type, v.brand or "", v.model or ""]).lower()]
    ratings = reviews.summary(db, vehicle_ids=[v.id for _, v in rows])
    demo = _is_demo(db)
    return [{**_vehicle(p, v, ratings.get(v.id)), "is_demo": demo} for p, v in rows]


def vehicle(db: Session, profile_id: uuid.UUID) -> dict:
    row = _vehicle_rows(db).filter(VehicleProfile.id == profile_id).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")
    p, v = row
    return {**_vehicle(p, v, reviews.summary(db, vehicle_ids=[v.id]).get(v.id)),
            "is_demo": _is_demo(db), "reviews": reviews.public_reviews(db, vehicle_id=v.id)}


def _driver_rows(db: Session):
    return (db.query(DriverProfile, Driver).join(Driver, Driver.id == DriverProfile.driver_id)
            .filter(DriverProfile.published.isnot(None), Driver.status == "ACTIVE"))


def _driver(profile: DriverProfile, rating) -> dict:
    p = profile.published
    return {
        "id": profile.id, "display_name": p.get("display_name") or "", "bio": p.get("bio"),
        "years_experience": p.get("years_experience"), "languages": p.get("languages") or [],
        "rating_avg": rating[0] if rating else None, "rating_count": rating[1] if rating else 0,
        "published_at": profile.published_at,
    }


def drivers(db: Session) -> list[dict]:
    rows = _driver_rows(db).order_by(DriverProfile.published_at.desc()).limit(200).all()
    ratings = reviews.summary(db, driver_ids=[d.id for _, d in rows])
    faces = _faces(db, [d for _, d in rows])
    return [{**_driver(p, ratings.get(d.id)), **faces.get(d.id, {})} for p, d in rows]


def driver(db: Session, profile_id: uuid.UUID) -> dict:
    row = _driver_rows(db).filter(DriverProfile.id == profile_id).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver not found")
    p, d = row
    return {**_driver(p, reviews.summary(db, driver_ids=[d.id]).get(d.id)),
            **_faces(db, [d]).get(d.id, {}), "reviews": reviews.public_reviews(db, driver_id=d.id)}
