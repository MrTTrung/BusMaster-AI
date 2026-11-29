from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.models.vehicle import Vehicle


class VehicleRepository:
    def get(self, db: Session, vehicle_id: str) -> Optional[Vehicle]:
        return db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()

    def get_by_plate(self, db: Session, license_plate: str) -> Optional[Vehicle]:
        return db.query(Vehicle).filter(Vehicle.license_plate == license_plate.upper()).first()

    def get_multi(
        self,
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Vehicle]:
        query = db.query(Vehicle)
        if search:
            search_term = f"%{search.lower()}%"
            query = query.filter(
                or_(
                    Vehicle.license_plate.ilike(search_term),
                    Vehicle.vehicle_type.ilike(search_term),
                    Vehicle.brand.ilike(search_term),
                    Vehicle.model.ilike(search_term),
                )
            )
        if status:
            query = query.filter(Vehicle.status == status)
        return query.offset(skip).limit(limit).all()

    def count(self, db: Session, search: Optional[str] = None, status: Optional[str] = None) -> int:
        query = db.query(Vehicle)
        if search:
            search_term = f"%{search.lower()}%"
            query = query.filter(
                or_(
                    Vehicle.license_plate.ilike(search_term),
                    Vehicle.vehicle_type.ilike(search_term),
                    Vehicle.brand.ilike(search_term),
                    Vehicle.model.ilike(search_term),
                )
            )
        if status:
            query = query.filter(Vehicle.status == status)
        return query.count()

    def create(self, db: Session, obj_in: dict) -> Vehicle:
        db_obj = Vehicle(**obj_in)
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def update(self, db: Session, db_obj: Vehicle, obj_in: dict) -> Vehicle:
        for field, value in obj_in.items():
            if value is not None or field == "is_active":
                setattr(db_obj, field, value)
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def remove(self, db: Session, db_obj: Vehicle) -> Vehicle:
        db.delete(db_obj)
        db.commit()
        return db_obj


vehicle_repo = VehicleRepository()
