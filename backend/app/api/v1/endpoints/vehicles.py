from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.user import User
from app.schemas.vehicle import VehicleCreate, VehicleUpdate, VehicleStatusUpdate, VehicleResponse
from app.services.vehicle import vehicle_service

router = APIRouter()


@router.get("/", response_model=dict)
def get_vehicles(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "STAFF")),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    search: Optional[str] = None,
    status: Optional[str] = None,
):
    result = vehicle_service.get_multi(db, skip=skip, limit=limit, search=search, status=status)
    # Convert to response format
    items = []
    for v in result["items"]:
        items.append({
            "id": str(v.id),
            "license_plate": v.license_plate,
            "vehicle_type": v.vehicle_type,
            "seat_capacity": v.seat_capacity,
            "brand": v.brand,
            "model": v.model,
            "manufacture_year": v.manufacture_year,
            "fuel_consumption": float(v.fuel_consumption) if v.fuel_consumption else None,
            "status": v.status,
            "registration_expiry": v.registration_expiry,
            "insurance_expiry": v.insurance_expiry,
            "current_odometer": float(v.current_odometer) if v.current_odometer else None,
            "is_active": v.is_active,
            "created_at": v.created_at,
            "updated_at": v.updated_at,
        })
    return {"items": items, "total": result["total"], "skip": result["skip"], "limit": result["limit"]}


@router.get("/{vehicle_id}", response_model=dict)
def get_vehicle(
    vehicle_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "STAFF")),
):
    v = vehicle_service.get(db, vehicle_id)
    return {
        "id": str(v.id),
        "license_plate": v.license_plate,
        "vehicle_type": v.vehicle_type,
        "seat_capacity": v.seat_capacity,
        "brand": v.brand,
        "model": v.model,
        "manufacture_year": v.manufacture_year,
        "fuel_consumption": float(v.fuel_consumption) if v.fuel_consumption else None,
        "status": v.status,
        "registration_expiry": v.registration_expiry,
        "insurance_expiry": v.insurance_expiry,
        "current_odometer": float(v.current_odometer) if v.current_odometer else None,
        "is_active": v.is_active,
        "created_at": v.created_at,
        "updated_at": v.updated_at,
    }


@router.post("/", response_model=dict, status_code=201)
def create_vehicle(
    vehicle_in: VehicleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "STAFF")),
):
    v = vehicle_service.create(db, vehicle_in)
    return {
        "id": str(v.id),
        "license_plate": v.license_plate,
        "vehicle_type": v.vehicle_type,
        "seat_capacity": v.seat_capacity,
        "brand": v.brand,
        "model": v.model,
        "manufacture_year": v.manufacture_year,
        "fuel_consumption": float(v.fuel_consumption) if v.fuel_consumption else None,
        "status": v.status,
        "registration_expiry": v.registration_expiry,
        "insurance_expiry": v.insurance_expiry,
        "current_odometer": float(v.current_odometer) if v.current_odometer else None,
        "is_active": v.is_active,
        "created_at": v.created_at,
        "updated_at": v.updated_at,
    }


@router.put("/{vehicle_id}", response_model=dict)
def update_vehicle(
    vehicle_id: UUID,
    vehicle_in: VehicleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "STAFF")),
):
    v = vehicle_service.update(db, vehicle_id, vehicle_in)
    return {
        "id": str(v.id),
        "license_plate": v.license_plate,
        "vehicle_type": v.vehicle_type,
        "seat_capacity": v.seat_capacity,
        "brand": v.brand,
        "model": v.model,
        "manufacture_year": v.manufacture_year,
        "fuel_consumption": float(v.fuel_consumption) if v.fuel_consumption else None,
        "status": v.status,
        "registration_expiry": v.registration_expiry,
        "insurance_expiry": v.insurance_expiry,
        "current_odometer": float(v.current_odometer) if v.current_odometer else None,
        "is_active": v.is_active,
        "created_at": v.created_at,
        "updated_at": v.updated_at,
    }


@router.patch("/{vehicle_id}/status", response_model=dict)
def update_vehicle_status(
    vehicle_id: UUID,
    status_update: VehicleStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "STAFF")),
):
    v = vehicle_service.update_status(db, vehicle_id, status_update.status)
    return {
        "id": str(v.id),
        "license_plate": v.license_plate,
        "vehicle_type": v.vehicle_type,
        "seat_capacity": v.seat_capacity,
        "brand": v.brand,
        "model": v.model,
        "manufacture_year": v.manufacture_year,
        "fuel_consumption": float(v.fuel_consumption) if v.fuel_consumption else None,
        "status": v.status,
        "registration_expiry": v.registration_expiry,
        "insurance_expiry": v.insurance_expiry,
        "current_odometer": float(v.current_odometer) if v.current_odometer else None,
        "is_active": v.is_active,
        "created_at": v.created_at,
        "updated_at": v.updated_at,
    }
