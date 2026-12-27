"""Likes, saves, comments, reports, moderation, operator follow and profile
(SOC-3, SOC-4, SOC-5). Company scope: the session is the account's company
(tenancy + RLS), so a trip or comment of another company is "not found".

Assumptions (SOCIAL_MOBILITY_SPEC.md §3.2, changeable by the owner):
- SOC-A1 comments show at once; users report; only ADMIN hides/unhides with a
  reason (audited); STAFF sees the queue of its branch, read-only.
- SOC-A2 author identity is never public: a label set by the server from the
  role (customer handle, "Nhà xe · <company>", approved driver name).
- SOC-A3 one reply level. SOC-A4 the author edits or soft-deletes while VISIBLE.
- SOC-A5 anti-spam: per-user window limit, no duplicate body within 60 s on
  the same trip, 1..1000 characters, one report per user and comment, and a
  separate per-account window limit on reports (every role, approved 2026-12-28).
"""

from __future__ import annotations

import hashlib
import hmac
import uuid
from datetime import timedelta
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.tenancy import current_organization
from app.models.driver import Driver
from app.models.mobility import RideTrip
from app.models.organization import Organization
from app.models.profile import DriverProfile, VehicleProfile
from app.models.review import Review
from app.models.social import Comment, CommentReport, OperatorFollow, TripLike, TripSave
from app.models.user import User
from app.models.vehicle import Vehicle
from app.services import audit
from app.services.ai.guard import AIRequestLimiter
from app.services.mobility.common import commit, conflict, fail, not_found, now, unprocessable
from app.services.social import demo_dataset, notify

comment_limiter = AIRequestLimiter(settings.SOCIAL_COMMENT_MAX_PER_WINDOW, settings.SOCIAL_COMMENT_WINDOW_SECONDS)
report_limiter = AIRequestLimiter(settings.SOCIAL_REPORT_MAX_PER_WINDOW, settings.SOCIAL_REPORT_WINDOW_SECONDS)
DUPLICATE_WINDOW = timedelta(seconds=60)


def _role(user: User) -> str:
    return (user.role or "").upper()


def _trip(db: Session, trip_id: uuid.UUID) -> RideTrip:
    trip = db.query(RideTrip).filter(RideTrip.id == trip_id).first()
    if trip is None:
        raise fail(db, not_found("Trip"))
    return trip


# ---- likes and saves (idempotent; the primary key refuses duplicates) --------------
def _toggle(db: Session, model, user: User, trip_id: uuid.UUID, on: bool) -> dict:
    _trip(db, trip_id)
    row = db.get(model, (trip_id, user.id))
    if on and row is None:
        db.add(model(ride_trip_id=trip_id, user_id=user.id))
        try:
            db.commit()
        except IntegrityError:  # the same click twice at once: already there
            db.rollback()
    elif not on and row is not None:
        db.delete(row)
        commit(db)
    count = db.query(func.count()).select_from(model).filter(model.ride_trip_id == trip_id).scalar() or 0
    return {"active": on, "count": int(count)}


def like(db: Session, user: User, trip_id: uuid.UUID, on: bool) -> dict:
    return _toggle(db, TripLike, user, trip_id, on)


def save(db: Session, user: User, trip_id: uuid.UUID, on: bool) -> dict:
    return _toggle(db, TripSave, user, trip_id, on)


def saved_trip_ids(db: Session, user: User, limit: int = 100) -> list[uuid.UUID]:
    return [r[0] for r in db.query(TripSave.ride_trip_id).filter(TripSave.user_id == user.id)
            .order_by(TripSave.created_at.desc()).limit(limit)]


# ---- author labels (SOC-A2) ------------------------------------------------------
def _handle(user_id: uuid.UUID) -> str:
    digest = hmac.new(settings.SECRET_KEY.encode(), user_id.bytes, hashlib.sha256).hexdigest()
    return digest[:6].upper()


def _labels(db: Session, author_ids: set[uuid.UUID]) -> dict:
    if not author_ids:
        return {}
    users = {u.id: u for u in db.query(User).filter(User.id.in_(author_ids))}
    org = db.get(Organization, current_organization(db))
    driver_names = {d.user_id: (p.published or {}).get("display_name") for p, d in (
        db.query(DriverProfile, Driver).join(Driver, Driver.id == DriverProfile.driver_id)
        .filter(Driver.user_id.in_(author_ids), DriverProfile.published.isnot(None)))}
    out = {}
    for uid in author_ids:
        role = _role(users[uid]) if uid in users else ""
        if role in ("ADMIN", "STAFF"):
            out[uid] = {"label": f"Nhà xe · {org.name if org else ''}".strip(" ·"), "kind": "OPERATOR"}
        elif role == "DRIVER":
            out[uid] = {"label": driver_names.get(uid) or "Tài xế", "kind": "DRIVER"}
        else:
            out[uid] = {"label": f"Khách hàng #{_handle(uid)}", "kind": "CUSTOMER"}
        # Seeded people of a demo company are fictional: their invented name and picture may be shown.
        if org is not None and org.is_demo and uid in users and demo_dataset.is_fictional(users[uid].email):
            if out[uid]["kind"] != "OPERATOR":  # staff answer for the company, not as a person
                out[uid]["avatar"] = demo_dataset.avatar(users[uid].email)
            if role == "CUSTOMER":
                out[uid]["label"] = users[uid].full_name
    return out


def _view(c: Comment, labels: dict, viewer: Optional[User], reply_count: int = 0) -> dict:
    visible = c.status == "VISIBLE"
    return {
        "id": c.id, "ride_trip_id": c.ride_trip_id, "parent_id": c.parent_id,
        "body": c.body if visible else None, "status": c.status,
        "author": labels.get(c.author_id, {"label": "", "kind": "CUSTOMER"}),
        "created_at": c.created_at, "edited_at": c.edited_at, "reply_count": reply_count,
        "is_mine": bool(viewer is not None and c.author_id == viewer.id),
    }


# ---- comments ----------------------------------------------------------------
def list_comments(db: Session, trip_id: uuid.UUID, *, viewer: Optional[User], skip: int, limit: int) -> dict:
    """Top-level comments, newest first, each with its replies (oldest first).
    HIDDEN/DELETED comments keep their place only when they have visible replies."""
    _trip(db, trip_id)
    limit = max(1, min(limit, 50))
    visible_reply_parents = (db.query(Comment.parent_id).filter(Comment.ride_trip_id == trip_id,
                                                                Comment.parent_id.isnot(None), Comment.status == "VISIBLE"))
    top = db.query(Comment).filter(Comment.ride_trip_id == trip_id, Comment.parent_id.is_(None),
                                   (Comment.status == "VISIBLE") | Comment.id.in_(visible_reply_parents))
    total = top.count()
    parents = top.order_by(Comment.created_at.desc(), Comment.id).offset(max(0, skip)).limit(limit).all()
    replies = (db.query(Comment).filter(Comment.parent_id.in_([p.id for p in parents]), Comment.status == "VISIBLE")
               .order_by(Comment.created_at, Comment.id).all()) if parents else []
    labels = _labels(db, {c.author_id for c in [*parents, *replies]})
    by_parent: dict = {}
    for r in replies:
        by_parent.setdefault(r.parent_id, []).append(r)
    items = [{**_view(p, labels, viewer, len(by_parent.get(p.id, []))),
              "replies": [_view(r, labels, viewer) for r in by_parent.get(p.id, [])]} for p in parents]
    return {"items": items, "total": total, "skip": max(0, skip), "limit": limit}


def _clean(db: Session, body: str) -> str:
    text_ = (body or "").strip()
    if not text_:
        raise fail(db, unprocessable("Comment is empty"))
    if len(text_) > 1000:
        raise fail(db, unprocessable("Comment is too long"))
    return text_


def create_comment(db: Session, user: User, trip_id: uuid.UUID, body: str, parent_id: Optional[uuid.UUID]) -> dict:
    _trip(db, trip_id)
    text_ = _clean(db, body)
    parent = None
    if parent_id is not None:
        parent = db.query(Comment).filter(Comment.id == parent_id, Comment.ride_trip_id == trip_id).first()
        if parent is None:
            raise fail(db, not_found("Comment"))
        if parent.parent_id is not None:
            raise fail(db, unprocessable("Reply to the original comment"))  # SOC-A3: one level
        if parent.status != "VISIBLE":
            raise fail(db, conflict("This comment is no longer visible"))
    duplicate = (db.query(Comment.id).filter(Comment.author_id == user.id, Comment.ride_trip_id == trip_id,
                                             Comment.body == text_, Comment.created_at > now() - DUPLICATE_WINDOW).first())
    if duplicate is not None:
        raise fail(db, conflict("Duplicate comment"))
    retry_after = comment_limiter.hit(str(user.id))
    if retry_after is not None:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many comments, try again later",
                            headers={"Retry-After": str(retry_after)})
    comment = Comment(ride_trip_id=trip_id, author_id=user.id, parent_id=parent_id, body=text_)
    db.add(comment)
    db.flush()
    if parent is not None:
        notify.stage_reply(db, parent.author_id, user, trip_id, comment.id)
    commit(db)
    return _view(comment, _labels(db, {user.id}), user)


def _own_visible(db: Session, user: User, comment_id: uuid.UUID) -> Comment:
    c = db.query(Comment).filter(Comment.id == comment_id).with_for_update().first()
    if c is None or c.author_id != user.id:  # someone else's comment behaves as unknown
        raise fail(db, not_found("Comment"))
    if c.status != "VISIBLE":
        raise fail(db, conflict("Only a visible comment can be changed"))
    return c


def edit_comment(db: Session, user: User, comment_id: uuid.UUID, body: str) -> dict:
    c = _own_visible(db, user, comment_id)
    c.body = _clean(db, body)
    c.edited_at = c.updated_at = now()
    commit(db)
    return _view(c, _labels(db, {user.id}), user)


def delete_comment(db: Session, user: User, comment_id: uuid.UUID) -> None:
    c = _own_visible(db, user, comment_id)
    c.status = "DELETED"  # SOC-A4: soft delete, kept as evidence if it was reported
    c.updated_at = now()
    commit(db)


def my_comments(db: Session, user: User, limit: int = 100) -> list[dict]:
    rows = (db.query(Comment).filter(Comment.author_id == user.id, Comment.status != "DELETED")
            .order_by(Comment.created_at.desc()).limit(limit).all())
    labels = _labels(db, {user.id})
    return [{**_view(c, labels, user), "body": c.body, "moderation_reason": c.moderation_reason} for c in rows]


# ---- reports and moderation -----------------------------------------------------
def report(db: Session, user: User, comment_id: uuid.UUID, reason: str, note: Optional[str]) -> dict:
    c = db.query(Comment).filter(Comment.id == comment_id).first()
    if c is None or c.status == "DELETED":
        raise fail(db, not_found("Comment"))
    if c.author_id == user.id:
        raise fail(db, unprocessable("You cannot report your own comment"))
    account = str(user.id)
    db.add(CommentReport(comment_id=c.id, reporter_id=user.id, reason=reason, note=(note or "").strip() or None))
    try:
        db.flush()  # the unique key refuses a duplicate here, also a simultaneous one, before it can use the quota
    except IntegrityError as exc:
        db.rollback()
        raise conflict("You already reported this comment") from exc
    retry_after = report_limiter.hit(account)
    if retry_after is not None:
        db.rollback()  # over the limit: the report is not kept
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many reports, try again later",
                            headers={"Retry-After": str(retry_after)})
    commit(db)
    return {"reported": True}


def _report_view(r: CommentReport, c: Comment, trip: RideTrip, labels: dict) -> dict:
    return {"id": r.id, "reason": r.reason, "note": r.note, "status": r.status, "created_at": r.created_at,
            "handled_at": r.handled_at,
            "comment": {"id": c.id, "body": c.body, "status": c.status, "moderation_reason": c.moderation_reason,
                        "author": labels.get(c.author_id), "created_at": c.created_at},
            "trip": {"id": trip.id, "departure_time": trip.departure_time, "branch_id": trip.branch_id}}


def list_reports(db: Session, user: User, report_status: Optional[str]) -> list[dict]:
    query = (db.query(CommentReport, Comment, RideTrip)
             .join(Comment, Comment.id == CommentReport.comment_id).join(RideTrip, RideTrip.id == Comment.ride_trip_id))
    if _role(user) == "STAFF":  # SOC-A1: read-only queue of the assigned branch; unassigned sees nothing
        if user.branch_id is None:
            return []
        query = query.filter(RideTrip.branch_id == user.branch_id)
    if report_status:
        query = query.filter(CommentReport.status == report_status)
    rows = query.order_by(CommentReport.created_at.desc()).limit(200).all()
    labels = _labels(db, {c.author_id for _, c, _ in rows})
    return [_report_view(r, c, t, labels) for r, c, t in rows]


def _comment_for_update(db: Session, comment_id: uuid.UUID) -> Comment:
    c = db.query(Comment).filter(Comment.id == comment_id).with_for_update().first()
    if c is None:
        raise fail(db, not_found("Comment"))
    return c


def _close_reports(db: Session, user: User, comment_id: uuid.UUID, outcome: str) -> None:
    (db.query(CommentReport).filter(CommentReport.comment_id == comment_id, CommentReport.status == "OPEN")
     .update({CommentReport.status: outcome, CommentReport.handled_by: user.id, CommentReport.handled_at: now()},
             synchronize_session=False))


def hide(db: Session, user: User, comment_id: uuid.UUID, reason: str) -> dict:
    c = _comment_for_update(db, comment_id)
    if c.status != "VISIBLE":
        raise fail(db, conflict(f"A {c.status} comment cannot be hidden"))
    before = {"status": c.status}
    c.status, c.moderation_reason, c.moderated_by, c.moderated_at = "HIDDEN", reason, user.id, now()
    c.updated_at = now()
    _close_reports(db, user, c.id, "ACTIONED")
    audit.stage(db, user, "social_comment.hide", target_type="social_comments", target_id=c.id,
                before=before, after={"status": "HIDDEN"}, reason=reason)
    commit(db)
    return {"id": c.id, "status": c.status}


def unhide(db: Session, user: User, comment_id: uuid.UUID) -> dict:
    c = _comment_for_update(db, comment_id)
    if c.status != "HIDDEN":
        raise fail(db, conflict("Only a hidden comment can be shown again"))
    c.status, c.moderated_by, c.moderated_at = "VISIBLE", user.id, now()
    c.updated_at = now()
    audit.stage(db, user, "social_comment.unhide", target_type="social_comments", target_id=c.id,
                before={"status": "HIDDEN", "reason": c.moderation_reason}, after={"status": "VISIBLE"})
    c.moderation_reason = None
    commit(db)
    return {"id": c.id, "status": c.status}


def dismiss_report(db: Session, user: User, report_id: uuid.UUID) -> dict:
    r = db.query(CommentReport).filter(CommentReport.id == report_id).with_for_update().first()
    if r is None:
        raise fail(db, not_found("Report"))
    if r.status != "OPEN":
        raise fail(db, conflict("The report is already handled"))
    r.status, r.handled_by, r.handled_at = "DISMISSED", user.id, now()
    audit.stage(db, user, "social_report.dismiss", target_type="social_reports", target_id=r.id,
                before={"status": "OPEN"}, after={"status": "DISMISSED"})
    commit(db)
    return {"id": r.id, "status": r.status}


# ---- operator (the public site's company, SOC-Q1) ----------------------------------
def operator_profile(db: Session, viewer: Optional[User] = None) -> dict:
    org = db.get(Organization, current_organization(db))
    if org is None:
        raise fail(db, not_found("Operator"))
    trips = dict(db.query(RideTrip.status, func.count()).group_by(RideTrip.status).all())
    vehicles = (db.query(func.count()).select_from(VehicleProfile).join(Vehicle, Vehicle.id == VehicleProfile.vehicle_id)
                .filter(VehicleProfile.published.isnot(None), Vehicle.is_active.is_(True)).scalar() or 0)
    drivers = (db.query(func.count()).select_from(DriverProfile).join(Driver, Driver.id == DriverProfile.driver_id)
               .filter(DriverProfile.published.isnot(None), Driver.status == "ACTIVE").scalar() or 0)
    rating = db.query(func.avg(Review.rating), func.count()).filter(Review.status == "VISIBLE").one()
    followers = db.query(func.count()).select_from(OperatorFollow).scalar() or 0
    return {
        "name": org.name, "slug": org.code if org.is_demo else None, "is_demo": bool(org.is_demo), "follower_count": int(followers),
        "vehicle_count": int(vehicles), "driver_count": int(drivers),
        "trips": {"upcoming": int(trips.get("SCHEDULED", 0) + trips.get("OPEN", 0)),
                  "running": int(trips.get("IN_PROGRESS", 0)), "completed": int(trips.get("COMPLETED", 0))},
        "rating_avg": round(float(rating[0]), 2) if rating[0] is not None else None, "rating_count": int(rating[1] or 0),
        "is_following": None if viewer is None else db.get(OperatorFollow, (org.id, viewer.id)) is not None,
    }


def follow(db: Session, user: User, on: bool) -> dict:
    org_id = current_organization(db)
    row = db.get(OperatorFollow, (org_id, user.id))
    if on and row is None:
        db.add(OperatorFollow(organization_id=org_id, user_id=user.id))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
    elif not on and row is not None:
        db.delete(row)
        commit(db)
    followers = db.query(func.count()).select_from(OperatorFollow).scalar() or 0
    return {"active": on, "count": int(followers)}
