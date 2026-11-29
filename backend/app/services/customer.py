from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.repositories.customer import customer_repo
from app.schemas.customer import CustomerCreate, CustomerUpdate


class CustomerService:
    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
    ):
        customers = customer_repo.get_multi(db, skip=skip, limit=limit, search=search)
        total = customer_repo.count(db, search=search)
        return {"items": customers, "total": total, "skip": skip, "limit": limit}

    def get(self, db: Session, customer_id: UUID):
        customer = customer_repo.get(db, customer_id)
        if not customer:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Customer not found",
            )
        return customer

    def create(self, db: Session, customer_in: CustomerCreate):
        if customer_in.user_id is not None:
            user = customer_repo.get_user(db, customer_in.user_id)
            if not user:
                raise HTTPException(
                    status_code=http_status.HTTP_404_NOT_FOUND,
                    detail="User not found",
                )
            existing = customer_repo.get_by_user_id(db, customer_in.user_id)
            if existing:
                raise HTTPException(
                    status_code=http_status.HTTP_409_CONFLICT,
                    detail="Customer already exists for this user",
                )

        obj_data = customer_in.model_dump()
        try:
            return customer_repo.create(db, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def update(self, db: Session, customer_id: UUID, customer_in: CustomerUpdate):
        customer = self.get(db, customer_id)

        if customer_in.user_id is not None:
            user = customer_repo.get_user(db, customer_in.user_id)
            if not user:
                raise HTTPException(
                    status_code=http_status.HTTP_404_NOT_FOUND,
                    detail="User not found",
                )
            existing = customer_repo.get_by_user_id(db, customer_in.user_id)
            if existing and existing.id != customer.id:
                raise HTTPException(
                    status_code=http_status.HTTP_409_CONFLICT,
                    detail="Customer already exists for this user",
                )

        obj_data = customer_in.model_dump(exclude_unset=True)
        if obj_data.get("user_id") is None:
            obj_data.pop("user_id", None)

        try:
            return customer_repo.update(db, customer, obj_data)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    @staticmethod
    def _integrity_error(exc: IntegrityError) -> HTTPException:
        message = str(exc.orig).lower()
        if "customers_user_id_fkey" in message or "foreign key" in message:
            return HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )
        if "user_id" in message:
            return HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail="Customer already exists for this user",
            )
        return HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Customer data conflicts with existing data",
        )


customer_service = CustomerService()
