from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.maintenance import Maintenance
from app.models.user import User
from app.schemas.maintenance import (
    MaintenanceCreate,
    MaintenanceListResponse,
    MaintenanceResponse,
    MaintenanceUpdate,
)
from app.services.maintenance import maintenance_service

router = APIRouter()

MAINTENANCE_ROLES = ("ADMIN", "STAFF")


def _maintenance_response(record: Maintenance) -> MaintenanceResponse:
    return MaintenanceResponse(
        id=record.id,
        vehicle_id=record.vehicle_id,
        maintenance_type=record.maintenance_type,
        start_date=record.start_date,
        end_date=record.end_date,
        odometer=record.odometer,
        cost=record.cost,
        description=record.description,
        next_due_date=record.next_due_date,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@router.get(
    "/vehicles/{vehicle_id}/maintenance",
    response_model=MaintenanceListResponse,
)
def get_vehicle_maintenance(
    vehicle_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MAINTENANCE_ROLES)),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    result = maintenance_service.get_for_vehicle(
        db, vehicle_id, skip=skip, limit=limit
    )
    return MaintenanceListResponse(
        items=[
            _maintenance_response(record) for record in result["items"]
        ],
        total=result["total"],
        skip=result["skip"],
        limit=result["limit"],
    )


@router.post(
    "/vehicles/{vehicle_id}/maintenance",
    response_model=MaintenanceResponse,
    status_code=201,
)
def create_vehicle_maintenance(
    vehicle_id: UUID,
    maintenance_in: MaintenanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MAINTENANCE_ROLES)),
):
    record = maintenance_service.create(db, vehicle_id, maintenance_in)
    return _maintenance_response(record)


@router.get("/maintenance", response_model=MaintenanceListResponse)
def get_maintenance_records(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MAINTENANCE_ROLES)),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    vehicle_id: Optional[UUID] = Query(None),
):
    result = maintenance_service.get_multi(
        db, skip=skip, limit=limit, vehicle_id=vehicle_id
    )
    return MaintenanceListResponse(
        items=[
            _maintenance_response(record) for record in result["items"]
        ],
        total=result["total"],
        skip=result["skip"],
        limit=result["limit"],
    )


@router.get(
    "/maintenance/{maintenance_id}", response_model=MaintenanceResponse
)
def get_maintenance_record(
    maintenance_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MAINTENANCE_ROLES)),
):
    record = maintenance_service.get(db, maintenance_id)
    return _maintenance_response(record)


@router.put(
    "/maintenance/{maintenance_id}", response_model=MaintenanceResponse
)
def update_maintenance_record(
    maintenance_id: UUID,
    maintenance_in: MaintenanceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MAINTENANCE_ROLES)),
):
    record = maintenance_service.update(db, maintenance_id, maintenance_in)
    return _maintenance_response(record)
