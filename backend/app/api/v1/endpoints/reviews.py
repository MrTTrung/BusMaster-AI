"""Reviews (SM-E2). Roles here; rules in app/services/reviews."""

from __future__ import annotations

from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.user import User
from app.schemas.review import EligibleTrip, HideIn, ReviewCreate, ReviewResponse
from app.services import reviews as service

router = APIRouter()
CUSTOMER = require_roles("CUSTOMER")
STAFF = require_roles("ADMIN", "STAFF")
ADMIN = require_roles("ADMIN")


@router.get("/eligible", response_model=list[EligibleTrip])
def eligible(db: Session = Depends(get_db), user: User = Depends(CUSTOMER)):
    return service.eligible(db, user)


@router.get("/mine", response_model=list[ReviewResponse])
def mine(db: Session = Depends(get_db), user: User = Depends(CUSTOMER)):
    return [service.view(db, r) for r in service.mine(db, user)]


@router.post("", response_model=ReviewResponse, status_code=201)
def create(data: ReviewCreate, db: Session = Depends(get_db), user: User = Depends(CUSTOMER)):
    return service.view(db, service.create(db, user, data))


@router.get("", response_model=list[ReviewResponse])
def list_reviews(status: Optional[Literal["VISIBLE", "HIDDEN"]] = None,
                 subject: Optional[Literal["VEHICLE", "DRIVER"]] = None,
                 db: Session = Depends(get_db), _: User = Depends(STAFF)):
    return [service.view(db, r) for r in service.list_all(db, status, subject)]


@router.post("/{review_id}/hide", response_model=ReviewResponse)
def hide(review_id: UUID, data: HideIn, db: Session = Depends(get_db), user: User = Depends(ADMIN)):
    return service.view(db, service.set_hidden(db, user, review_id, True, data.reason))


@router.post("/{review_id}/unhide", response_model=ReviewResponse)
def unhide(review_id: UUID, db: Session = Depends(get_db), user: User = Depends(ADMIN)):
    return service.view(db, service.set_hidden(db, user, review_id, False, None))
