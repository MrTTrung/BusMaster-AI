"""Vehicle documents (SM-D1). Contract: API_INTEGRATION_CONTRACT.md §16.4."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

DocType = Literal["REGISTRATION", "INSURANCE", "INSPECTION", "BADGE", "TRANSPORT_LICENSE", "OTHER"]
DocStatus = Literal["PENDING_VERIFICATION", "EXPIRED", "EXPIRING", "VALID"]
AlertLevel = Literal["OVERDUE", "D1", "D7", "D15", "D30"]


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class _Dates(_In):
    @model_validator(mode="after")
    def _order(self):
        issued, expires = getattr(self, "issued_on", None), getattr(self, "expires_on", None)
        if issued and expires and expires < issued:
            raise ValueError("expires_on must not be before issued_on")
        return self


class VehicleDocumentCreate(_Dates):
    vehicle_id: UUID
    doc_type: DocType
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    document_number: Optional[str] = Field(default=None, min_length=1, max_length=100)
    issuer: Optional[str] = Field(default=None, min_length=1, max_length=255)
    issued_on: Optional[date] = None
    expires_on: Optional[date] = None
    note: Optional[str] = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _other_needs_title(self):
        if self.doc_type == "OTHER" and not self.title:
            raise ValueError("title is required for an OTHER document")
        return self


class VehicleDocumentUpdate(_Dates):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    document_number: Optional[str] = Field(default=None, max_length=100)
    issuer: Optional[str] = Field(default=None, max_length=255)
    issued_on: Optional[date] = None
    expires_on: Optional[date] = None
    note: Optional[str] = Field(default=None, max_length=2000)


class VehicleDocumentResponse(BaseModel):
    id: UUID
    vehicle_id: UUID
    vehicle_plate: str
    doc_type: DocType
    title: Optional[str] = None
    document_number: Optional[str] = None
    issuer: Optional[str] = None
    issued_on: Optional[date] = None
    expires_on: Optional[date] = None
    note: Optional[str] = None
    status: DocStatus
    days_left: Optional[int] = None
    alert: Optional[AlertLevel] = None
    verified_by: Optional[UUID] = None
    verified_by_name: Optional[str] = None
    verified_at: Optional[datetime] = None
    updated_at: datetime


class DocumentHistoryEntry(BaseModel):
    occurred_at: datetime
    action: str
    actor_name: Optional[str] = None
    actor_role: Optional[str] = None
    changes: Optional[dict[str, Any]] = None
