"""Public showcase (SM-E1): no account needed, public company only."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.tenant import get_public_db
from app.schemas.showcase import ShowcaseDriver, ShowcaseDriverDetail, ShowcaseVehicle, ShowcaseVehicleDetail
from app.services import showcase as service
from app.services.social import network

router = APIRouter()


@router.get("/vehicles", response_model=list[ShowcaseVehicle])
def vehicles(seats_min: Optional[int] = Query(None, ge=1, le=100), vehicle_type: Optional[str] = Query(None, max_length=50),
             q: Optional[str] = Query(None, max_length=100), db: Session = Depends(get_public_db)):
    if net := network.companies(db):
        return network.vehicles(net, seats_min=seats_min, vehicle_type=vehicle_type, q=q)
    return service.vehicles(db, seats_min=seats_min, vehicle_type=vehicle_type, q=q)


@router.get("/vehicles/{profile_id}", response_model=ShowcaseVehicleDetail)
def vehicle(profile_id: UUID, db: Session = Depends(get_public_db)):
    if net := network.companies(db):
        return network.vehicle(net, profile_id)
    return service.vehicle(db, profile_id)


@router.get("/drivers", response_model=list[ShowcaseDriver])
def drivers(db: Session = Depends(get_public_db)):
    if net := network.companies(db):
        return network.drivers(net)
    return service.drivers(db)


@router.get("/drivers/{profile_id}", response_model=ShowcaseDriverDetail)
def driver(profile_id: UUID, db: Session = Depends(get_public_db)):
    if net := network.companies(db):
        return network.driver(net, profile_id)
    return service.driver(db, profile_id)
