from typing import List, Optional
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.price_rule import PriceRule


class PriceRuleRepository:
    def _apply_filters(
        self,
        query,
        vehicle_type: Optional[str],
        seat_capacity: Optional[int],
        is_active: Optional[bool],
    ):
        if vehicle_type is not None:
            query = query.filter(
                func.lower(PriceRule.vehicle_type)
                == vehicle_type.strip().lower()
            )
        if seat_capacity is not None:
            query = query.filter(PriceRule.seat_capacity == seat_capacity)
        if is_active is not None:
            query = query.filter(PriceRule.is_active == is_active)
        return query

    def get(self, db: Session, price_rule_id: UUID) -> Optional[PriceRule]:
        return db.get(PriceRule, price_rule_id)

    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        vehicle_type: Optional[str] = None,
        seat_capacity: Optional[int] = None,
        is_active: Optional[bool] = None,
    ) -> List[PriceRule]:
        query = self._apply_filters(
            db.query(PriceRule), vehicle_type, seat_capacity, is_active
        )
        return (
            query.order_by(PriceRule.created_at.desc(), PriceRule.id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def count(
        self,
        db: Session,
        vehicle_type: Optional[str] = None,
        seat_capacity: Optional[int] = None,
        is_active: Optional[bool] = None,
    ) -> int:
        return self._apply_filters(
            db.query(PriceRule), vehicle_type, seat_capacity, is_active
        ).count()

    def create(self, db: Session, obj_in: dict) -> PriceRule:
        db_obj = PriceRule(**obj_in)
        db.add(db_obj)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise
        db.refresh(db_obj)
        return db_obj

    def update(
        self, db: Session, db_obj: PriceRule, obj_in: dict
    ) -> PriceRule:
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


price_rule_repo = PriceRuleRepository()
