"""Vehicle documents (SM-D1). Roles here; rules in app/services/vehicle_documents."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.user import User
from app.schemas.vehicle_document import (
    DocStatus, DocType, DocumentHistoryEntry, VehicleDocumentCreate, VehicleDocumentResponse, VehicleDocumentUpdate,
)
from app.services import vehicle_documents as service

router = APIRouter()
STAFF = require_roles("ADMIN", "STAFF")
ADMIN = require_roles("ADMIN")


@router.get("", response_model=list[VehicleDocumentResponse])
def list_documents(db: Session = Depends(get_db), _: User = Depends(STAFF), vehicle_id: Optional[UUID] = None,
                   doc_type: Optional[DocType] = None, status: Optional[DocStatus] = None,
                   alerts_only: bool = Query(False, description="Only documents with a 30/15/7/1-day or overdue alert")):
    return service.list_documents(db, vehicle_id=vehicle_id, doc_type=doc_type, doc_status_filter=status,
                                  alerts_only=alerts_only)


@router.post("", response_model=VehicleDocumentResponse, status_code=201)
def create_document(data: VehicleDocumentCreate, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return service.view(db, service.create(db, user, data))


@router.get("/{doc_id}", response_model=VehicleDocumentResponse)
def get_document(doc_id: UUID, db: Session = Depends(get_db), _: User = Depends(STAFF)):
    return service.view(db, service.get(db, doc_id))


@router.patch("/{doc_id}", response_model=VehicleDocumentResponse)
def update_document(doc_id: UUID, data: VehicleDocumentUpdate, db: Session = Depends(get_db),
                    user: User = Depends(STAFF)):
    return service.view(db, service.update(db, user, doc_id, data))


@router.post("/{doc_id}/verify", response_model=VehicleDocumentResponse)
def verify_document(doc_id: UUID, db: Session = Depends(get_db), user: User = Depends(ADMIN)):
    return service.view(db, service.verify(db, user, doc_id))


@router.get("/{doc_id}/history", response_model=list[DocumentHistoryEntry])
def document_history(doc_id: UUID, db: Session = Depends(get_db), _: User = Depends(STAFF)):
    return service.history(db, doc_id)
