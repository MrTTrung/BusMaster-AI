"""Vehicle documents and expiry alerts (Smart Mobility SM-D1, decision part 3).

- Types: REGISTRATION, INSURANCE, INSPECTION, BADGE, TRANSPORT_LICENSE, OTHER.
  One current document per (vehicle, type) except OTHER (database unique
  index); a renewal is an update and the audit log keeps the history.
- Status, computed on read (Asia/Ho_Chi_Minh calendar, D-09):
  PENDING_VERIFICATION until someone verifies it, then EXPIRED (past the
  expiry date), EXPIRING (30 days or fewer left) or VALID.
- Alerts at 30/15/7/1 days and while overdue, in the application only (no SMS
  or e-mail). An alert is shown whatever the verification state.
- Changing the number, issuer or dates of a verified document clears the
  verification: it must be verified again.
- ADMIN and STAFF record documents; verification is done by ADMIN
  (assumption SM-Q9 in the workstream, like stop approval SM-Q5).
- No file is stored: file storage is not approved (Q-04).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.audit_log import AuditLog
from app.models.user import User
from app.models.vehicle import Vehicle
from app.models.vehicle_document import VehicleDocument
from app.schemas.vehicle_document import VehicleDocumentCreate, VehicleDocumentUpdate
from app.services import audit

BUSINESS_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
EXPIRING_DAYS = 30
ALERT_STEPS = ((1, "D1"), (7, "D7"), (15, "D15"), (30, "D30"))
REVERIFY_FIELDS = ("document_number", "issuer", "issued_on", "expires_on")
FIELDS = ("doc_type", "title", "document_number", "issuer", "issued_on", "expires_on", "note")


def today() -> date:
    return datetime.now(BUSINESS_TZ).date()


def _error(code: int, detail: str, db: Session | None = None) -> HTTPException:
    if db is not None:
        db.rollback()
    return HTTPException(status_code=code, detail=detail)


def days_left(doc: VehicleDocument, on: date) -> Optional[int]:
    return None if doc.expires_on is None else (doc.expires_on - on).days


def alert_level(left: Optional[int]) -> Optional[str]:
    if left is None:
        return None
    if left < 0:
        return "OVERDUE"
    for limit, level in ALERT_STEPS:
        if left <= limit:
            return level
    return None


def doc_status(doc: VehicleDocument, on: date) -> str:
    if doc.verified_at is None:
        return "PENDING_VERIFICATION"
    left = days_left(doc, on)
    if left is not None and left < 0:
        return "EXPIRED"
    if left is not None and left <= EXPIRING_DAYS:
        return "EXPIRING"
    return "VALID"


def view(db: Session, doc: VehicleDocument, on: date | None = None) -> dict:
    on = on or today()
    left = days_left(doc, on)
    verifier = db.get(User, doc.verified_by) if doc.verified_by else None
    return {
        **{f: getattr(doc, f) for f in FIELDS}, "id": doc.id, "vehicle_id": doc.vehicle_id,
        "vehicle_plate": doc.vehicle.license_plate, "status": doc_status(doc, on), "days_left": left,
        "alert": alert_level(left), "verified_by": doc.verified_by,
        "verified_by_name": verifier.full_name if verifier else None, "verified_at": doc.verified_at,
        "updated_at": doc.updated_at,
    }


def _query(db: Session):
    return db.query(VehicleDocument).options(selectinload(VehicleDocument.vehicle))


def get(db: Session, doc_id: uuid.UUID) -> VehicleDocument:
    doc = _query(db).filter(VehicleDocument.id == doc_id).first()
    if doc is None:
        raise _error(status.HTTP_404_NOT_FOUND, "Document not found", db)
    return doc


def list_documents(db: Session, *, vehicle_id: Optional[uuid.UUID], doc_type: Optional[str],
                   doc_status_filter: Optional[str], alerts_only: bool) -> list[dict]:
    query = _query(db)
    if vehicle_id:
        query = query.filter(VehicleDocument.vehicle_id == vehicle_id)
    if doc_type:
        query = query.filter(VehicleDocument.doc_type == doc_type)
    on = today()
    rows = [view(db, d, on) for d in query.order_by(VehicleDocument.expires_on.asc().nullslast()).limit(2000)]
    if doc_status_filter:
        rows = [r for r in rows if r["status"] == doc_status_filter]
    if alerts_only:
        rows = [r for r in rows if r["alert"] is not None]
    return rows


def _snapshot(doc: VehicleDocument) -> dict:
    return audit.snapshot(doc, (*FIELDS, "verified_by", "verified_at"))


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise _error(status.HTTP_409_CONFLICT,
                     "This vehicle already has a document of this type: update it instead") from exc


def create(db: Session, user: User, data: VehicleDocumentCreate) -> VehicleDocument:
    if db.query(Vehicle.id).filter(Vehicle.id == data.vehicle_id).first() is None:
        raise _error(status.HTTP_404_NOT_FOUND, "Vehicle not found", db)
    doc = VehicleDocument(**data.model_dump(), created_by=user.id)
    db.add(doc)
    audit.stage(db, user, "vehicle_document.create", new_of=VehicleDocument, after=_snapshot)
    _commit(db)
    return get(db, doc.id)


def update(db: Session, user: User, doc_id: uuid.UUID, data: VehicleDocumentUpdate) -> VehicleDocument:
    doc = get(db, doc_id)
    changes = data.model_dump(exclude_unset=True)
    if doc.doc_type == "OTHER" and "title" in changes and not changes["title"]:
        raise _error(status.HTTP_422_UNPROCESSABLE_ENTITY, "title is required for an OTHER document", db)
    before = _snapshot(doc)
    for field, value in changes.items():
        setattr(doc, field, value if value != "" else None)
    issued, expires = doc.issued_on, doc.expires_on
    if issued and expires and expires < issued:
        raise _error(status.HTTP_422_UNPROCESSABLE_ENTITY, "expires_on must not be before issued_on", db)
    reverify = doc.verified_at is not None and any(before[f] != _snapshot(doc)[f] for f in REVERIFY_FIELDS)
    if reverify:
        doc.verified_by, doc.verified_at = None, None
    doc.updated_at = func.now()
    audit.stage(db, user, "vehicle_document.update", target=doc, before=before, after=_snapshot,
                verification_cleared=reverify)
    _commit(db)
    return get(db, doc.id)


def verify(db: Session, user: User, doc_id: uuid.UUID) -> VehicleDocument:
    doc = get(db, doc_id)
    if doc.verified_at is not None:
        raise _error(status.HTTP_409_CONFLICT, "This document is already verified", db)
    before = _snapshot(doc)
    doc.verified_by, doc.verified_at = user.id, datetime.now(timezone.utc)
    doc.updated_at = func.now()
    audit.stage(db, user, "vehicle_document.verify", target=doc, before=before, after=_snapshot)
    _commit(db)
    return get(db, doc.id)


def history(db: Session, doc_id: uuid.UUID) -> list[dict]:
    get(db, doc_id)  # 404 for another company's or an unknown document
    rows = (db.query(AuditLog, User.full_name).outerjoin(User, User.id == AuditLog.actor_user_id)
            .filter(AuditLog.target_type == "vehicle_documents", AuditLog.target_id == str(doc_id))
            .order_by(AuditLog.occurred_at.desc()).limit(200).all())
    return [{"occurred_at": a.occurred_at, "action": a.action, "actor_name": name, "actor_role": a.actor_role,
             "changes": a.changes} for a, name in rows]
