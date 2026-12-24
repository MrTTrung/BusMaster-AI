"""Driver and vehicle public profiles (Smart Mobility SM-D2, decision SM-04).

Workflow: DRAFT -> PENDING_REVIEW -> APPROVED or REJECTED.
- Editing content: DRAFT/REJECTED stay (or become) DRAFT; PENDING_REVIEW
  stays under review; an APPROVED profile goes back to PENDING_REVIEW
  ("re-review on important changes": every public field is important).
- Approve (ADMIN): the current content becomes the published snapshot.
- Reject (ADMIN, reason): the previous snapshot, if any, stays public.
- The public only reads ``published`` (Phase E); contact data is refused in
  public text by the schema.
Who edits: ADMIN/STAFF any profile; a DRIVER only their own driver profile.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional, Union

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.driver import Driver
from app.models.profile import DriverProfile, VehicleProfile
from app.models.user import User
from app.models.vehicle import Vehicle
from app.services import audit

Profile = Union[VehicleProfile, DriverProfile]
REQUIRED = {"vehicle": "headline", "driver": "display_name"}


def _error(db: Session, code: int, detail: str) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=code, detail=detail)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def content(p: Profile) -> dict:
    return {f: getattr(p, f) for f in p.CONTENT}


def _kind(p: Profile) -> str:
    return "vehicle" if isinstance(p, VehicleProfile) else "driver"


def view(db: Session, p: Profile) -> dict:
    if isinstance(p, VehicleProfile):
        subject_id, label = p.vehicle_id, db.get(Vehicle, p.vehicle_id).license_plate
    else:
        driver = db.get(Driver, p.driver_id)
        subject_id, label = p.driver_id, (db.get(User, driver.user_id).full_name if driver else "")
    current = content(p)
    return {
        "id": p.id, "kind": _kind(p), "subject_id": subject_id, "subject_label": label or "",
        "content": current, "status": p.status, "published": p.published, "published_at": p.published_at,
        "submitted_at": p.submitted_at, "reviewed_at": p.reviewed_at, "review_note": p.review_note,
        "has_unpublished_changes": p.published != current, "updated_at": p.updated_at,
    }


def _snapshot(p: Profile) -> dict:
    return audit.snapshot(p, (*p.CONTENT, "status"))


# ---- lookup -------------------------------------------------------------------
def _subject_exists(db: Session, kind: str, subject_id: uuid.UUID) -> None:
    model = Vehicle if kind == "vehicle" else Driver
    if db.query(model.id).filter(model.id == subject_id).first() is None:
        raise _error(db, status.HTTP_404_NOT_FOUND, f"{kind.capitalize()} not found")


def find(db: Session, kind: str, subject_id: uuid.UUID, *, lock: bool = False) -> Optional[Profile]:
    model, column = (VehicleProfile, VehicleProfile.vehicle_id) if kind == "vehicle" else (DriverProfile, DriverProfile.driver_id)
    query = db.query(model).filter(column == subject_id)
    return (query.with_for_update() if lock else query).first()


def get(db: Session, kind: str, subject_id: uuid.UUID) -> Profile:
    _subject_exists(db, kind, subject_id)
    profile = find(db, kind, subject_id)
    if profile is None:
        raise _error(db, status.HTTP_404_NOT_FOUND, "Profile not created yet")
    return profile


def own_driver_id(db: Session, user: User) -> uuid.UUID:
    driver = db.query(Driver).filter(Driver.user_id == user.id).first()
    if driver is None:
        raise _error(db, status.HTTP_404_NOT_FOUND, "Driver profile not found")
    return driver.id


def list_profiles(db: Session, kind: str, profile_status: Optional[str]) -> list[Profile]:
    model = VehicleProfile if kind == "vehicle" else DriverProfile
    query = db.query(model)
    if profile_status:
        query = query.filter(model.status == profile_status)
    return query.order_by(model.updated_at.desc()).limit(500).all()


# ---- workflow -----------------------------------------------------------------
def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:  # two first saves at once
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Profile was changed at the same time, retry") from exc


def save(db: Session, user: User, kind: str, subject_id: uuid.UUID, data: dict) -> Profile:
    _subject_exists(db, kind, subject_id)
    profile = find(db, kind, subject_id, lock=True)
    created = profile is None
    if created:
        profile = VehicleProfile(vehicle_id=subject_id) if kind == "vehicle" else DriverProfile(driver_id=subject_id)
        profile.status = "DRAFT"
        for f in profile.CONTENT:
            setattr(profile, f, [] if f in ("amenities", "languages") else None)
        db.add(profile)
    before = None if created else _snapshot(profile)
    changed = created or any(getattr(profile, f) != data.get(f) for f in profile.CONTENT)
    for f in profile.CONTENT:
        setattr(profile, f, data.get(f))
    if changed:
        if profile.status == "APPROVED":
            profile.status, profile.submitted_at = "PENDING_REVIEW", _now()  # re-review (SM-04)
        elif profile.status == "REJECTED":
            profile.status = "DRAFT"
        profile.updated_by = user.id
        profile.updated_at = func.now()
        if created:
            audit.stage(db, user, f"{kind}_profile.create", new_of=type(profile), after=_snapshot)
        else:
            audit.stage(db, user, f"{kind}_profile.update", target=profile, before=before, after=_snapshot)
    _commit(db)
    return find(db, kind, subject_id)


def submit(db: Session, user: User, kind: str, subject_id: uuid.UUID) -> Profile:
    profile = get(db, kind, subject_id)
    if profile.status not in ("DRAFT", "REJECTED"):
        raise _error(db, status.HTTP_409_CONFLICT, f"A {profile.status} profile cannot be submitted")
    if not getattr(profile, REQUIRED[kind]):
        raise _error(db, status.HTTP_422_UNPROCESSABLE_ENTITY, f"{REQUIRED[kind]} is required before review")
    profile.status, profile.submitted_at, profile.updated_at = "PENDING_REVIEW", _now(), func.now()
    audit.stage(db, user, f"{kind}_profile.submit", target=profile, after={"status": "PENDING_REVIEW"})
    _commit(db)
    return find(db, kind, subject_id)


def review(db: Session, user: User, kind: str, subject_id: uuid.UUID, approve: bool, reason: Optional[str]) -> Profile:
    profile = get(db, kind, subject_id)
    if profile.status != "PENDING_REVIEW":
        raise _error(db, status.HTTP_409_CONFLICT, "Only a profile waiting for review can be reviewed")
    if approve and not getattr(profile, REQUIRED[kind]):
        raise _error(db, status.HTTP_422_UNPROCESSABLE_ENTITY, f"{REQUIRED[kind]} is required")
    profile.reviewed_by, profile.reviewed_at, profile.updated_at = user.id, _now(), func.now()
    if approve:
        profile.status, profile.review_note = "APPROVED", None
        profile.published, profile.published_at = audit.snapshot(profile, profile.CONTENT), _now()
    else:
        profile.status, profile.review_note = "REJECTED", reason
    audit.stage(db, user, f"{kind}_profile.{'approve' if approve else 'reject'}", target=profile,
                after={"status": profile.status, **({"reason": reason} if reason else {})})
    _commit(db)
    return find(db, kind, subject_id)
