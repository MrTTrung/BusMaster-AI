from datetime import date as date_cls
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.schedule import Schedule
from app.models.user import User
from app.schemas.schedule import (
    ScheduleCreate,
    ScheduleListResponse,
    ScheduleResponse,
    ScheduleStatusUpdate,
    ScheduleUpdate,
)
from app.services.schedule import schedule_service

router = APIRouter()

VIEW_ROLES = ("ADMIN", "STAFF")
MANAGE_ROLES = ("ADMIN", "STAFF")


def _schedule_response(schedule: Schedule) -> ScheduleResponse:
    vehicle = schedule.vehicle
    driver = schedule.driver
    driver_user = driver.user if driver else None
    return ScheduleResponse(
        id=schedule.id,
        vehicle_id=schedule.vehicle_id,
        driver_id=schedule.driver_id,
        trip_id=schedule.trip_id,
        booking_id=schedule.booking_id,
        vehicle_license_plate=(
            vehicle.license_plate if vehicle else None
        ),
        driver_name=driver_user.full_name if driver_user else None,
        start_time=schedule.start_time,
        end_time=schedule.end_time,
        status=schedule.status,
        include_deadhead=schedule.include_deadhead,
        created_at=schedule.created_at,
        updated_at=schedule.updated_at,
    )


@router.get("", response_model=ScheduleListResponse)
@router.get("/", response_model=ScheduleListResponse, include_in_schema=False)
def get_schedules(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VIEW_ROLES)),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    search: Optional[str] = Query(None, max_length=100),
    status: Optional[str] = Query(None, max_length=20),
    vehicle_id: Optional[UUID] = Query(None),
    driver_id: Optional[UUID] = Query(None),
    trip_id: Optional[UUID] = Query(None),
    date_: Optional[date_cls] = Query(None, alias="date"),
):
    result = schedule_service.get_multi(
        db,
        current_user,
        skip=skip,
        limit=limit,
        search=search,
        status=status,
        vehicle_id=vehicle_id,
        driver_id=driver_id,
        trip_id=trip_id,
        day=date_,
    )
    return ScheduleListResponse(
        items=[_schedule_response(item) for item in result["items"]],
        total=result["total"],
        skip=result["skip"],
        limit=result["limit"],
    )


@router.get("/{schedule_id}", response_model=ScheduleResponse)
def get_schedule(
    schedule_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VIEW_ROLES)),
):
    schedule = schedule_service.get(db, schedule_id, current_user)
    return _schedule_response(schedule)


@router.post("", response_model=ScheduleResponse, status_code=201)
@router.post(
    "/",
    response_model=ScheduleResponse,
    status_code=201,
    include_in_schema=False,
)
def create_schedule(
    schedule_in: ScheduleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    schedule = schedule_service.create(db, schedule_in, current_user)
    return _schedule_response(schedule)


@router.put("/{schedule_id}", response_model=ScheduleResponse)
def update_schedule(
    schedule_id: UUID,
    schedule_in: ScheduleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    schedule = schedule_service.update(
        db, schedule_id, schedule_in, current_user
    )
    return _schedule_response(schedule)


@router.patch("/{schedule_id}/status", response_model=ScheduleResponse)
def update_schedule_status(
    schedule_id: UUID,
    status_update: ScheduleStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    schedule = schedule_service.update_status(
        db, schedule_id, status_update.status, current_user
    )
    return _schedule_response(schedule)
