"""Vehicle running costs (ERP-1). ADMIN/STAFF record and read; ADMIN voids."""

from __future__ import annotations

from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.user import User
from app.schemas.vehicle_cost import CostCategory, CostIn, CostPage, CostResponse, VehicleCostSummary, VoidIn
from app.services import vehicle_costs as service

router = APIRouter()
STAFF = require_roles("ADMIN", "STAFF")
ADMIN = require_roles("ADMIN")


@router.get("/summary", response_model=list[VehicleCostSummary])
def summary(date_from: date, date_to: date, vehicle_id: Optional[UUID] = None,
            db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return service.summary(db, vehicle_id=vehicle_id, date_from=date_from, date_to=date_to)


@router.get("", response_model=CostPage)
def list_costs(vehicle_id: Optional[UUID] = None, category: Optional[CostCategory] = None,
               date_from: Optional[date] = None, date_to: Optional[date] = None, include_voided: bool = False,
               skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
               db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return service.list_costs(db, vehicle_id=vehicle_id, category=category, date_from=date_from, date_to=date_to,
                              include_voided=include_voided, skip=skip, limit=limit)


@router.post("", response_model=CostResponse, status_code=201)
def create(data: CostIn, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return service.view(db, service.create(db, user, data.model_dump()))


@router.post("/{cost_id}/void", response_model=CostResponse)
def void(cost_id: UUID, data: VoidIn, db: Session = Depends(get_db), user: User = Depends(ADMIN)):
    return service.view(db, service.void(db, user, cost_id, data.reason))
