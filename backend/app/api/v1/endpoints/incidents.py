from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.incident import Incident
from app.models.user import User
from app.schemas.incident import (
    IncidentCreate,
    IncidentListResponse,
    IncidentResponse,
    IncidentUpdate,
    TripIncidentCreate,
)
from app.services.incident import incident_service

router = APIRouter()

VIEW_MANAGE_ROLES = ("ADMIN", "STAFF")
TRIP_REPORT_ROLES = ("DRIVER", "ADMIN", "STAFF")


def _incident_response(incident: Incident) -> IncidentResponse:
    return IncidentResponse(
        id=incident.id,
        incident_type=incident.incident_type,
        category=incident.category,
        description=incident.description,
        occurred_at=incident.occurred_at,
        vehicle_id=incident.vehicle_id,
        driver_id=incident.driver_id,
        trip_id=incident.trip_id,
        schedule_id=incident.schedule_id,
        created_at=incident.created_at,
        updated_at=incident.updated_at,
    )


@router.get("/incidents", response_model=IncidentListResponse)
def get_incidents(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VIEW_MANAGE_ROLES)),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    search: Optional[str] = Query(None, max_length=100),
    incident_type: Optional[str] = Query(None, max_length=20),
    category: Optional[str] = Query(None, max_length=30),
    vehicle_id: Optional[UUID] = Query(None),
    driver_id: Optional[UUID] = Query(None),
    trip_id: Optional[UUID] = Query(None),
    schedule_id: Optional[UUID] = Query(None),
):
    result = incident_service.get_multi(
        db,
        skip=skip,
        limit=limit,
        search=search,
        incident_type=incident_type,
        category=category,
        vehicle_id=vehicle_id,
        driver_id=driver_id,
        trip_id=trip_id,
        schedule_id=schedule_id,
    )
    return IncidentListResponse(
        items=[
            _incident_response(incident) for incident in result["items"]
        ],
        total=result["total"],
        skip=result["skip"],
        limit=result["limit"],
    )


@router.post("/incidents", response_model=IncidentResponse, status_code=201)
def create_incident(
    incident_in: IncidentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VIEW_MANAGE_ROLES)),
):
    incident = incident_service.create(db, incident_in)
    return _incident_response(incident)


@router.get("/incidents/{incident_id}", response_model=IncidentResponse)
def get_incident(
    incident_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VIEW_MANAGE_ROLES)),
):
    incident = incident_service.get(db, incident_id)
    return _incident_response(incident)


@router.put("/incidents/{incident_id}", response_model=IncidentResponse)
def update_incident(
    incident_id: UUID,
    incident_in: IncidentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VIEW_MANAGE_ROLES)),
):
    incident = incident_service.update(db, incident_id, incident_in)
    return _incident_response(incident)


@router.post(
    "/trips/{trip_id}/incidents",
    response_model=IncidentResponse,
    status_code=201,
)
def report_trip_incident(
    trip_id: UUID,
    incident_in: TripIncidentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*TRIP_REPORT_ROLES)),
):
    incident = incident_service.create_for_trip(
        db, trip_id, incident_in, current_user
    )
    return _incident_response(incident)
