"""Vehicle running costs (ERP-1) request and response models."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

CostCategory = Literal["FUEL", "TOLL", "OTHER"]


class CostIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    vehicle_id: UUID
    category: CostCategory
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    incurred_on: date
    liters: Optional[Decimal] = Field(None, gt=0, max_digits=10, decimal_places=2)
    odometer: Optional[Decimal] = Field(None, ge=0, max_digits=12, decimal_places=1)
    charter_trip_id: Optional[UUID] = None
    ride_trip_id: Optional[UUID] = None
    note: Optional[str] = Field(None, max_length=500)

    @model_validator(mode="after")
    def _consistent(self):
        if self.liters is not None and self.category != "FUEL":
            raise ValueError("liters is only for FUEL")
        if self.charter_trip_id and self.ride_trip_id:
            raise ValueError("link one trip at most")
        return self


class VoidIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=5, max_length=1000)


class CostResponse(BaseModel):
    id: UUID
    vehicle_id: UUID
    vehicle_plate: str
    category: CostCategory
    amount: Decimal
    incurred_on: date
    liters: Optional[Decimal] = None
    odometer: Optional[Decimal] = None
    charter_trip_id: Optional[UUID] = None
    ride_trip_id: Optional[UUID] = None
    note: Optional[str] = None
    status: Literal["RECORDED", "VOIDED"]
    void_reason: Optional[str] = None
    recorded_by_name: str
    created_at: datetime


class CostPage(BaseModel):
    items: list[CostResponse]
    total: int
    skip: int
    limit: int


class VehicleCostSummary(BaseModel):
    vehicle_id: UUID
    vehicle_plate: str
    fuel: Decimal
    toll: Decimal
    other: Decimal
    maintenance: Decimal
    total: Decimal
    fuel_liters: Decimal
