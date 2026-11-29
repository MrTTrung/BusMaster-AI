from typing import List, Optional
from uuid import UUID

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.driver import Driver
from app.models.user import User


class DriverRepository:
    def _apply_filters(self, query, search: Optional[str], status: Optional[str]):
        if search:
            search_term = f"%{search.strip()}%"
            query = query.outerjoin(User, Driver.user_id == User.id).filter(
                or_(
                    Driver.license_number.ilike(search_term),
                    Driver.license_class.ilike(search_term),
                    User.full_name.ilike(search_term),
                    User.phone.ilike(search_term),
                    User.email.ilike(search_term),
                )
            )
        if status:
            query = query.filter(Driver.status == status)
        return query

    def get(self, db: Session, driver_id: UUID) -> Optional[Driver]:
        return (
            db.query(Driver)
            .options(joinedload(Driver.user))
            .filter(Driver.id == driver_id)
            .first()
        )

    def get_by_user_id(self, db: Session, user_id: UUID) -> Optional[Driver]:
        return db.query(Driver).filter(Driver.user_id == user_id).first()

    def get_by_license(self, db: Session, license_number: str) -> Optional[Driver]:
        return (
            db.query(Driver)
            .filter(func.upper(Driver.license_number) == license_number.upper())
            .first()
        )

    def get_user(self, db: Session, user_id: UUID) -> Optional[User]:
        return db.get(User, user_id)

    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Driver]:
        query = self._apply_filters(db.query(Driver), search, status)
        return (
            query.options(joinedload(Driver.user))
            .order_by(Driver.created_at.desc(), Driver.id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count(
        self,
        db: Session,
        search: Optional[str] = None,
        status: Optional[str] = None,
    ) -> int:
        return self._apply_filters(db.query(Driver), search, status).count()

    def create(self, db: Session, obj_in: dict) -> Driver:
        db_obj = Driver(**obj_in)
        db.add(db_obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
        db.refresh(db_obj)
        return db_obj

    def update(self, db: Session, db_obj: Driver, obj_in: dict) -> Driver:
        for field, value in obj_in.items():
            if value is not None:
                setattr(db_obj, field, value)
        db.add(db_obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
        db.refresh(db_obj)
        return db_obj


driver_repo = DriverRepository()
