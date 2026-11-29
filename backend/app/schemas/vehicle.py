from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class VehicleBase(BaseModel):
    license_plate: str = Field(..., min_length=3, max_length=20)
    vehicle_type: str = Field(..., min_length=2, max_length=50)
    seat_capacity: int = Field(..., gt=0)
    brand: Optional[str] = Field(None, max_length=100)
    model: Optional[str] = Field(None, max_length=100)
    manufacture_year: Optional[int] = Field(None, ge=1900, le=2100)
    fuel_consumption: Optional[Decimal] = Field(None, ge=0)
    registration_expiry: Optional[date] = None
    insurance_expiry: Optional[date] = None
    current_odometer: Optional[Decimal] = Field(None, ge=0)

    @field_validator("license_plate")
    @classmethod
    def normalize_plate(cls, v: str) -> str:
        return v.strip().upper()


class VehicleCreate(VehicleBase):
    status: Optional[str] = Field(default="AVAILABLE")


class VehicleUpdate(BaseModel):
    license_plate: Optional[str] = Field(None, min_length=3, max_length=20)
    vehicle_type: Optional[str] = Field(None, min_length=2, max_length=50)
    seat_capacity: Optional[int] = Field(None, gt=0)
    brand: Optional[str] = Field(None, max_length=100)
    model: Optional[str] = Field(None, max_length=100)
    manufacture_year: Optional[int] = Field(None, ge=1900, le=2100)
    fuel_consumption: Optional[Decimal] = Field(None, ge=0)
    registration_expiry: Optional[date] = None
    insurance_expiry: Optional[date] = None
    current_odometer: Optional[Decimal] = Field(None, ge=0)
    status: Optional[str] = None
    is_active: Optional[bool] = None

    @field_validator("license_plate")
    @classmethod
    def normalize_plate(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return v.strip().upper()


class VehicleStatusUpdate(BaseModel):
    status: str = Field(...)


class VehicleResponse(VehicleBase):
    id: str
    status: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
