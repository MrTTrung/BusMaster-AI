import re
from typing import List, Optional
from uuid import UUID

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.user import User


def _phone_search_values(search: str) -> set[str]:
    cleaned = re.sub(r"[\s.\-()]", "", search)
    values = {cleaned}
    if cleaned.startswith("+84"):
        values.add(f"0{cleaned[3:]}")
    elif cleaned.startswith("0"):
        values.add(f"+84{cleaned[1:]}")
    return values


class CustomerRepository:
    def _apply_filters(self, query, search: Optional[str]):
        if search:
            search = search.strip()
        if search:
            filters = [Customer.full_name.ilike(f"%{search}%")]
            for phone_value in _phone_search_values(search):
                filters.append(Customer.phone.ilike(f"%{phone_value}%"))
            query = query.filter(or_(*filters))
        return query

    def get(self, db: Session, customer_id: UUID) -> Optional[Customer]:
        return db.query(Customer).filter(Customer.id == customer_id).first()

    def get_by_user_id(self, db: Session, user_id: UUID) -> Optional[Customer]:
        return db.query(Customer).filter(Customer.user_id == user_id).first()

    def get_user(self, db: Session, user_id: UUID) -> Optional[User]:
        return db.get(User, user_id)

    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
    ) -> List[Customer]:
        query = self._apply_filters(db.query(Customer), search)
        return (
            query.order_by(Customer.created_at.desc(), Customer.id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count(self, db: Session, search: Optional[str] = None) -> int:
        return self._apply_filters(db.query(Customer), search).count()

    def create(self, db: Session, obj_in: dict) -> Customer:
        db_obj = Customer(**obj_in)
        db.add(db_obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
        db.refresh(db_obj)
        return db_obj

    def update(self, db: Session, db_obj: Customer, obj_in: dict) -> Customer:
        for field, value in obj_in.items():
            setattr(db_obj, field, value)
        db.add(db_obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
        db.refresh(db_obj)
        return db_obj


customer_repo = CustomerRepository()
