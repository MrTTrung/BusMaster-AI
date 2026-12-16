from typing import Optional
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.repositories.vehicle import vehicle_repo
from app.schemas.vehicle import VehicleCreate, VehicleUpdate


ALLOWED_STATUSES = ["AVAILABLE", "RESERVED", "IN_TRIP", "MAINTENANCE", "INACTIVE"]
DUPLICATE_PLATE = "License plate already exists"


def _duplicate_plate() -> HTTPException:
    # A duplicate plate is a conflict with an existing resource (409), not a
    # malformed request (TASK 18 BUG-04). The detail text is unchanged.
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_PLATE)


def _save(db: Session, write):
    """Run a repository write; the unique index on license_plate is the final
    guard when two requests pass the pre-check at the same time."""
    try:
        return write()
    except IntegrityError as exc:
        db.rollback()
        if "license_plate" in str(exc.orig).lower():
            raise _duplicate_plate() from exc
        raise


class VehicleService:
    def get_multi(self, db: Session, skip: int = 0, limit: int = 100, search: Optional[str] = None, status: Optional[str] = None):
        vehicles = vehicle_repo.get_multi(db, skip=skip, limit=limit, search=search, status=status)
        total = vehicle_repo.count(db, search=search, status=status)
        return {"items": vehicles, "total": total, "skip": skip, "limit": limit}

    def get(self, db: Session, vehicle_id: str):
        vehicle = vehicle_repo.get(db, vehicle_id)
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")
        return vehicle

    def create(self, db: Session, vehicle_in: VehicleCreate):
        existing = vehicle_repo.get_by_plate(db, vehicle_in.license_plate)
        if existing:
            raise _duplicate_plate()
        if vehicle_in.seat_capacity <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Seat capacity must be greater than 0")
        if vehicle_in.status and vehicle_in.status not in ALLOWED_STATUSES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid status. Allowed: {ALLOWED_STATUSES}")
        obj_data = vehicle_in.model_dump()
        return _save(db, lambda: vehicle_repo.create(db, obj_data))

    def update(self, db: Session, vehicle_id: str, vehicle_in: VehicleUpdate):
        vehicle = vehicle_repo.get(db, vehicle_id)
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")
        if vehicle_in.license_plate:
            existing = vehicle_repo.get_by_plate(db, vehicle_in.license_plate)
            if existing and existing.id != vehicle.id:
                raise _duplicate_plate()
        if vehicle_in.seat_capacity is not None and vehicle_in.seat_capacity <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Seat capacity must be greater than 0")
        if vehicle_in.status and vehicle_in.status not in ALLOWED_STATUSES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid status. Allowed: {ALLOWED_STATUSES}")
        obj_data = vehicle_in.model_dump(exclude_unset=True)
        return _save(db, lambda: vehicle_repo.update(db, vehicle, obj_data))

    def update_status(self, db: Session, vehicle_id: str, new_status: str):
        vehicle = vehicle_repo.get(db, vehicle_id)
        if not vehicle:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")
        if new_status not in ALLOWED_STATUSES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid status. Allowed: {ALLOWED_STATUSES}")
        return vehicle_repo.update(db, vehicle, {"status": new_status})


vehicle_service = VehicleService()
