from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.driver import Driver
from app.models.user import User
from app.schemas.driver import (
    DriverCreate,
    DriverListResponse,
    DriverResponse,
    DriverStatusUpdate,
    DriverUpdate,
)
from app.services.driver import driver_service

router = APIRouter()


def _driver_response(driver: Driver) -> DriverResponse:
    user = driver.user
    return DriverResponse(
        id=driver.id,
        user_id=driver.user_id,
        full_name=user.full_name if user else None,
        phone=user.phone if user else None,
        email=user.email if user else None,
        license_number=driver.license_number,
        license_class=driver.license_class,
        license_expiry=driver.license_expiry,
        status=driver.status,
        created_at=driver.created_at,
        updated_at=driver.updated_at,
    )


@router.get("", response_model=DriverListResponse)
@router.get("/", response_model=DriverListResponse, include_in_schema=False)
def get_drivers(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "STAFF")),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    search: Optional[str] = Query(None, max_length=100),
    status: Optional[str] = Query(None, max_length=20),
):
    result = driver_service.get_multi(
        db, skip=skip, limit=limit, search=search, status=status
    )
    return DriverListResponse(
        items=[_driver_response(driver) for driver in result["items"]],
        total=result["total"],
        skip=result["skip"],
        limit=result["limit"],
    )


@router.get("/{driver_id}", response_model=DriverResponse)
def get_driver(
    driver_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "STAFF")),
):
    driver = driver_service.get(db, driver_id)
    return _driver_response(driver)


@router.post("", response_model=DriverResponse, status_code=201)
@router.post("/", response_model=DriverResponse, status_code=201, include_in_schema=False)
def create_driver(
    driver_in: DriverCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN")),
):
    driver = driver_service.create(db, driver_in, actor=current_user)
    return _driver_response(driver)


@router.put("/{driver_id}", response_model=DriverResponse)
def update_driver(
    driver_id: UUID,
    driver_in: DriverUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "STAFF")),
):
    driver = driver_service.update(db, driver_id, driver_in)
    return _driver_response(driver)


@router.patch("/{driver_id}/status", response_model=DriverResponse)
def update_driver_status(
    driver_id: UUID,
    status_update: DriverStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "STAFF")),
):
    driver = driver_service.update_status(db, driver_id, status_update.status)
    return _driver_response(driver)
