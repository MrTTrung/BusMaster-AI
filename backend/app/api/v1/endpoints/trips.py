from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.trip import Trip
from app.models.trip_stop import TripStop
from app.models.user import User
from app.schemas.trip import (
    TripCreate,
    TripListResponse,
    TripResponse,
    TripStatusUpdate,
    TripStopResponse,
    TripUpdate,
)
from app.services.trip import trip_service

router = APIRouter()

VIEW_ROLES = ("ADMIN", "STAFF", "DRIVER")
MANAGE_ROLES = ("ADMIN", "STAFF")


def _trip_response(trip: Trip) -> TripResponse:
    vehicle = trip.vehicle
    driver = trip.driver
    driver_user = driver.user if driver else None
    return TripResponse(
        id=trip.id,
        booking_id=trip.booking_id,
        vehicle_id=trip.vehicle_id,
        driver_id=trip.driver_id,
        vehicle_license_plate=(
            vehicle.license_plate if vehicle else None
        ),
        driver_name=driver_user.full_name if driver_user else None,
        actual_start=trip.actual_start,
        actual_end=trip.actual_end,
        distance_km=(
            float(trip.distance_km)
            if trip.distance_km is not None
            else None
        ),
        status=trip.status,
        created_at=trip.created_at,
        updated_at=trip.updated_at,
    )


def _stop_response(stop: TripStop) -> TripStopResponse:
    return TripStopResponse(
        id=stop.id,
        trip_id=stop.trip_id,
        stop_order=stop.stop_order,
        stop_type=stop.stop_type,
        address=stop.address,
        lat=float(stop.lat) if stop.lat is not None else None,
        lng=float(stop.lng) if stop.lng is not None else None,
        planned_time=stop.planned_time,
    )


@router.get("", response_model=TripListResponse)
@router.get("/", response_model=TripListResponse, include_in_schema=False)
def get_trips(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VIEW_ROLES)),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    search: Optional[str] = Query(None, max_length=100),
    status: Optional[str] = Query(None, max_length=20),
    booking_id: Optional[UUID] = Query(None),
    vehicle_id: Optional[UUID] = Query(None),
    driver_id: Optional[UUID] = Query(None),
):
    result = trip_service.get_multi(
        db,
        current_user,
        skip=skip,
        limit=limit,
        search=search,
        status=status,
        booking_id=booking_id,
        vehicle_id=vehicle_id,
        driver_id=driver_id,
    )
    return TripListResponse(
        items=[_trip_response(trip) for trip in result["items"]],
        total=result["total"],
        skip=result["skip"],
        limit=result["limit"],
    )


@router.get("/{trip_id}/stops", response_model=list[TripStopResponse])
def get_trip_stops(
    trip_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VIEW_ROLES)),
):
    stops = trip_service.get_stops(db, trip_id, current_user)
    return [_stop_response(stop) for stop in stops]


@router.get("/{trip_id}", response_model=TripResponse)
def get_trip(
    trip_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VIEW_ROLES)),
):
    trip = trip_service.get(db, trip_id, current_user)
    return _trip_response(trip)


@router.post("", response_model=TripResponse, status_code=201)
@router.post(
    "/", response_model=TripResponse, status_code=201, include_in_schema=False
)
def create_trip(
    trip_in: TripCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    trip = trip_service.create(db, trip_in, current_user)
    return _trip_response(trip)


@router.put("/{trip_id}", response_model=TripResponse)
def update_trip(
    trip_id: UUID,
    trip_in: TripUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    trip = trip_service.update(db, trip_id, trip_in, current_user)
    return _trip_response(trip)


@router.patch("/{trip_id}/status", response_model=TripResponse)
def update_trip_status(
    trip_id: UUID,
    status_update: TripStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    trip = trip_service.update_status(
        db, trip_id, status_update.status, current_user, status_update.reason
    )
    return _trip_response(trip)
