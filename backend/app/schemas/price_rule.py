from datetime import date, datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _normalize_optional_text(value: Optional[str]) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip()
    if not normalized:
        raise ValueError("vehicle_type must not be empty")
    return normalized


def _validate_selector(
    vehicle_type: Optional[str], seat_capacity: Optional[int]
) -> None:
    # DATABASE.md §4.4 documents the applicability as "vehicle_type or
    # seat_capacity", so exactly one selector is required. A rule that applies
    # to everything is not a confirmed concept (OPEN).
    if (vehicle_type is None) == (seat_capacity is None):
        raise ValueError(
            "Exactly one of vehicle_type or seat_capacity is required"
        )


def _validate_effective_window(
    effective_from: Optional[date], effective_to: Optional[date]
) -> None:
    if effective_from is None or effective_to is None:
        return
    if effective_to < effective_from:
        raise ValueError(
            "effective_to must not be earlier than effective_from"
        )


class PriceRuleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_type: Optional[str] = Field(default=None, max_length=50)
    seat_capacity: Optional[int] = Field(default=None, ge=1)
    # Opaque payload. No key, money field, tariff or formula is interpreted
    # or validated here because the pricing formula is OPEN (Q5).
    rule_payload: dict[str, Any]
    # is_active is a documented Recommended column, not a status enum. The
    # caller must supply it; no default is invented.
    is_active: bool
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None

    @field_validator("vehicle_type", mode="before")
    @classmethod
    def normalize_vehicle_type(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(v)

    @model_validator(mode="after")
    def validate_rule(self):
        _validate_selector(self.vehicle_type, self.seat_capacity)
        _validate_effective_window(
            self.effective_from, self.effective_to
        )
        return self


class PriceRuleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_type: Optional[str] = Field(default=None, max_length=50)
    seat_capacity: Optional[int] = Field(default=None, ge=1)
    rule_payload: Optional[dict[str, Any]] = None
    is_active: Optional[bool] = None
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None

    @field_validator("vehicle_type", mode="before")
    @classmethod
    def normalize_vehicle_type(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(v)

    @model_validator(mode="after")
    def validate_update(self):
        non_nullable = {"rule_payload", "is_active"}
        for field in non_nullable & self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} must not be null")
        # When both selectors are supplied the XOR can be checked here; a
        # partial update is validated against the stored row by the service.
        if {
            "vehicle_type",
            "seat_capacity",
        } <= self.model_fields_set:
            _validate_selector(self.vehicle_type, self.seat_capacity)
        _validate_effective_window(
            self.effective_from, self.effective_to
        )
        return self


class PriceRuleStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # The documented column is is_active, not a status enum, so this endpoint
    # toggles that boolean rather than inventing ACTIVE/INACTIVE values.
    is_active: bool


class PriceRuleResponse(BaseModel):
    id: UUID
    vehicle_type: Optional[str] = None
    seat_capacity: Optional[int] = None
    rule_payload: dict[str, Any]
    is_active: bool
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None
    created_at: datetime
    updated_at: datetime


class PriceRuleListResponse(BaseModel):
    items: list[PriceRuleResponse]
    total: int
    skip: int
    limit: int
