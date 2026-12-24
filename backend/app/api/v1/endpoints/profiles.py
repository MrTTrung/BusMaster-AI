"""Driver and vehicle profiles (SM-D2). Roles here; workflow in app/services/profiles.

ADMIN/STAFF edit any profile and submit it; only ADMIN approves or rejects.
A DRIVER edits and submits only their own driver profile (/profiles/me/driver).
"""

from __future__ import annotations

from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.user import User
from app.schemas.profile import DriverProfileIn, ProfileResponse, ProfileStatus, RejectIn, VehicleProfileIn
from app.services import profiles as service

router = APIRouter()
STAFF = require_roles("ADMIN", "STAFF")
ADMIN = require_roles("ADMIN")
DRIVER = require_roles("DRIVER")
Kind = Literal["vehicles", "drivers"]


def _kind(kind: str) -> str:
    return "vehicle" if kind == "vehicles" else "driver"



# ---- driver's own profile (declared first: "/me/..." before "/{kind}/...") ----
@router.get("/me/driver", response_model=ProfileResponse)
def my_profile(db: Session = Depends(get_db), user: User = Depends(DRIVER)):
    return service.view(db, service.get(db, "driver", service.own_driver_id(db, user)))


@router.put("/me/driver", response_model=ProfileResponse)
def save_my_profile(data: DriverProfileIn, db: Session = Depends(get_db), user: User = Depends(DRIVER)):
    return service.view(db, service.save(db, user, "driver", service.own_driver_id(db, user), data.model_dump()))


@router.post("/me/driver/submit", response_model=ProfileResponse)
def submit_my_profile(db: Session = Depends(get_db), user: User = Depends(DRIVER)):
    return service.view(db, service.submit(db, user, "driver", service.own_driver_id(db, user)))


# ---- operations -----------------------------------------------------------------
@router.get("/{kind}", response_model=list[ProfileResponse])
def list_profiles(kind: Kind, status: Optional[ProfileStatus] = None, db: Session = Depends(get_db),
                  _: User = Depends(STAFF)):
    return [service.view(db, p) for p in service.list_profiles(db, _kind(kind), status)]


@router.get("/{kind}/{subject_id}", response_model=ProfileResponse)
def get_profile(kind: Kind, subject_id: UUID, db: Session = Depends(get_db), _: User = Depends(STAFF)):
    return service.view(db, service.get(db, _kind(kind), subject_id))


@router.put("/vehicles/{subject_id}", response_model=ProfileResponse)
def save_vehicle_profile(subject_id: UUID, data: VehicleProfileIn, db: Session = Depends(get_db),
                         user: User = Depends(STAFF)):
    return service.view(db, service.save(db, user, "vehicle", subject_id, data.model_dump()))


@router.put("/drivers/{subject_id}", response_model=ProfileResponse)
def save_driver_profile(subject_id: UUID, data: DriverProfileIn, db: Session = Depends(get_db),
                        user: User = Depends(STAFF)):
    return service.view(db, service.save(db, user, "driver", subject_id, data.model_dump()))


@router.post("/{kind}/{subject_id}/submit", response_model=ProfileResponse)
def submit_profile(kind: Kind, subject_id: UUID, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return service.view(db, service.submit(db, user, _kind(kind), subject_id))


@router.post("/{kind}/{subject_id}/approve", response_model=ProfileResponse)
def approve_profile(kind: Kind, subject_id: UUID, db: Session = Depends(get_db), user: User = Depends(ADMIN)):
    return service.view(db, service.review(db, user, _kind(kind), subject_id, True, None))


@router.post("/{kind}/{subject_id}/reject", response_model=ProfileResponse)
def reject_profile(kind: Kind, subject_id: UUID, data: RejectIn, db: Session = Depends(get_db),
                   user: User = Depends(ADMIN)):
    return service.view(db, service.review(db, user, _kind(kind), subject_id, False, data.reason))
