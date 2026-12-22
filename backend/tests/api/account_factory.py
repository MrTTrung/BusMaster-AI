"""Shared data factory for the TASK 21 account tests (registration, driver
membership, role changes). Every row it makes is removed afterwards; accounts
created through the API are found by the pytest e-mail domain."""

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import or_

from app.core.security import create_access_token, hash_password
from app.db.session import SessionLocal
from app.models.booking import Booking
from app.models.customer import Customer
from app.models.driver import Driver
from app.models.driver_application import DriverApplication
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle

DOMAIN = "pytest-t21.example.com"
PASSWORD = "Pytest-T21-Passw0rd"


def token() -> str:
    return uuid.uuid4().hex[:10]


def phone() -> str:
    return f"09{uuid.uuid4().int % 10**8:08d}"


def email() -> str:
    return f"t21.{token()}@{DOMAIN}"


def headers(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.id, user.role)}"}


class AccountWorld:
    def __init__(self):
        self.db = SessionLocal()
        self.vehicles: list[uuid.UUID] = []
        self.bookings: list[uuid.UUID] = []
        self.trips: list[uuid.UUID] = []

    def _add(self, obj):
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def user(self, role: str = "CUSTOMER", *, with_phone: bool = True, is_active: bool = True,
             with_customer: bool = True) -> User:
        user = self._add(User(
            id=uuid.uuid4(), full_name=f"Pytest T21 {role} {token()}", email=email(),
            phone=phone() if with_phone else None, password_hash=hash_password(PASSWORD, rounds=4),
            role=role, is_active=is_active,
        ))
        if role == "CUSTOMER" and with_customer:
            self._add(Customer(id=uuid.uuid4(), user_id=user.id, full_name=user.full_name,
                               phone=user.phone or phone(), email=user.email))
        return user

    def driver_profile(self, user: User, status: str = "ACTIVE") -> Driver:
        return self._add(Driver(
            id=uuid.uuid4(), user_id=user.id, license_number=f"PYT21-{token().upper()}",
            license_class="D", license_expiry=(datetime.now() + timedelta(days=365)).date(), status=status,
        ))

    def trip_for(self, driver: Driver, status: str = "PLANNED") -> Trip:
        owner = self.user("CUSTOMER")
        customer = self.db.query(Customer).filter(Customer.user_id == owner.id).one()
        vehicle = self._add(Vehicle(
            id=uuid.uuid4(), license_plate=f"PYT21-{token()[:6].upper()}", vehicle_type="Coach", seat_capacity=29,
            brand="Pytest", model=None, manufacture_year=2024, fuel_consumption=Decimal("20"), status="AVAILABLE",
            registration_expiry=None, insurance_expiry=None, current_odometer=Decimal("1"), is_active=True,
        ))
        self.vehicles.append(vehicle.id)
        start = datetime.now(timezone.utc) + timedelta(days=30)
        booking = self._add(Booking(
            id=uuid.uuid4(), customer_id=customer.id, pickup_address="A", destination="B", departure_time=start,
            return_time=start + timedelta(hours=3), passenger_count=10, requested_seat_capacity=29, status="CONFIRMED",
        ))
        self.bookings.append(booking.id)
        trip = self._add(Trip(id=uuid.uuid4(), booking_id=booking.id, vehicle_id=vehicle.id,
                              driver_id=driver.id, status=status))
        self.trips.append(trip.id)
        return trip

    def refresh(self, obj):
        self.db.expire_all()
        self.db.refresh(obj)
        return obj

    def cleanup(self):
        db = self.db
        db.rollback()
        ids = [r[0] for r in db.query(User.id).filter(User.email.like(f"%@{DOMAIN}")).all()]
        db.query(Trip).filter(Trip.id.in_(self.trips)).delete(synchronize_session=False)
        db.query(Booking).filter(Booking.id.in_(self.bookings)).delete(synchronize_session=False)
        db.query(Vehicle).filter(Vehicle.id.in_(self.vehicles)).delete(synchronize_session=False)
        db.query(DriverApplication).filter(
            or_(DriverApplication.user_id.in_(ids), DriverApplication.reviewed_by.in_(ids))
        ).delete(synchronize_session=False)
        db.query(Driver).filter(Driver.user_id.in_(ids)).delete(synchronize_session=False)
        db.query(Customer).filter(Customer.user_id.in_(ids)).delete(synchronize_session=False)
        db.query(User).filter(User.id.in_(ids)).delete(synchronize_session=False)
        db.commit()
        db.close()
