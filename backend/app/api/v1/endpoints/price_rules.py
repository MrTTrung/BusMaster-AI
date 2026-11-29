from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.price_rule import PriceRule
from app.models.user import User
from app.schemas.price_rule import (
    PriceRuleCreate,
    PriceRuleListResponse,
    PriceRuleResponse,
    PriceRuleStatusUpdate,
    PriceRuleUpdate,
)
from app.services.price_rule import price_rule_service

router = APIRouter()

VIEW_ROLES = ("ADMIN", "STAFF")
MANAGE_ROLES = ("ADMIN",)


def _price_rule_response(rule: PriceRule) -> PriceRuleResponse:
    return PriceRuleResponse(
        id=rule.id,
        vehicle_type=rule.vehicle_type,
        seat_capacity=rule.seat_capacity,
        rule_payload=rule.rule_payload,
        is_active=rule.is_active,
        effective_from=rule.effective_from,
        effective_to=rule.effective_to,
        created_at=rule.created_at,
        updated_at=rule.updated_at,
    )


@router.get("", response_model=PriceRuleListResponse)
@router.get(
    "/", response_model=PriceRuleListResponse, include_in_schema=False
)
def get_price_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VIEW_ROLES)),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    vehicle_type: Optional[str] = Query(None, max_length=50),
    seat_capacity: Optional[int] = Query(None, ge=1),
    is_active: Optional[bool] = Query(None),
):
    result = price_rule_service.get_multi(
        db,
        current_user,
        skip=skip,
        limit=limit,
        vehicle_type=vehicle_type,
        seat_capacity=seat_capacity,
        is_active=is_active,
    )
    return PriceRuleListResponse(
        items=[_price_rule_response(rule) for rule in result["items"]],
        total=result["total"],
        skip=result["skip"],
        limit=result["limit"],
    )


@router.get("/{price_rule_id}", response_model=PriceRuleResponse)
def get_price_rule(
    price_rule_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VIEW_ROLES)),
):
    rule = price_rule_service.get(db, price_rule_id, current_user)
    return _price_rule_response(rule)


@router.post("", response_model=PriceRuleResponse, status_code=201)
@router.post(
    "/",
    response_model=PriceRuleResponse,
    status_code=201,
    include_in_schema=False,
)
def create_price_rule(
    rule_in: PriceRuleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    rule = price_rule_service.create(db, rule_in, current_user)
    return _price_rule_response(rule)


@router.put("/{price_rule_id}", response_model=PriceRuleResponse)
def update_price_rule(
    price_rule_id: UUID,
    rule_in: PriceRuleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    rule = price_rule_service.update(
        db, price_rule_id, rule_in, current_user
    )
    return _price_rule_response(rule)


@router.patch(
    "/{price_rule_id}/status", response_model=PriceRuleResponse
)
def update_price_rule_status(
    price_rule_id: UUID,
    status_update: PriceRuleStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MANAGE_ROLES)),
):
    rule = price_rule_service.update_status(
        db, price_rule_id, status_update.is_active, current_user
    )
    return _price_rule_response(rule)
