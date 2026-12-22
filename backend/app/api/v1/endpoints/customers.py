from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.user import User
from app.schemas.customer import (
    CustomerCreate,
    CustomerListResponse,
    CustomerResponse,
    CustomerUpdate,
)
from app.schemas.account import MyProfileResponse, MyProfileUpdate
from app.services.account import account_service
from app.services.customer import customer_service

router = APIRouter()


@router.get("", response_model=CustomerListResponse)
@router.get("/", response_model=CustomerListResponse, include_in_schema=False)
def get_customers(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "STAFF")),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    search: Optional[str] = Query(None, max_length=100),
):
    result = customer_service.get_multi(db, skip=skip, limit=limit, search=search)
    return CustomerListResponse(
        items=[
            CustomerResponse.model_validate(customer)
            for customer in result["items"]
        ],
        total=result["total"],
        skip=result["skip"],
        limit=result["limit"],
    )


# Own profile (TASK 21). Declared before /{customer_id}. The account is read
# from the token only, so no id in the request can point at someone else.
@router.get("/me", response_model=MyProfileResponse)
def read_my_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("CUSTOMER")),
):
    return account_service.profile(db, current_user)


@router.patch("/me", response_model=MyProfileResponse)
def update_my_profile(
    profile_in: MyProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("CUSTOMER")),
):
    return account_service.update_profile(db, current_user, profile_in)


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(
    customer_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "STAFF")),
):
    customer = customer_service.get(db, customer_id)
    return CustomerResponse.model_validate(customer)


@router.post("", response_model=CustomerResponse, status_code=201)
@router.post(
    "/", response_model=CustomerResponse, status_code=201, include_in_schema=False
)
def create_customer(
    customer_in: CustomerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "STAFF")),
):
    customer = customer_service.create(db, customer_in)
    return CustomerResponse.model_validate(customer)


@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: UUID,
    customer_in: CustomerUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "STAFF")),
):
    customer = customer_service.update(db, customer_id, customer_in)
    return CustomerResponse.model_validate(customer)
