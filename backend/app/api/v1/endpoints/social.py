"""Social Mobility API (docs/enterprise/SOCIAL_MOBILITY_SPEC.md §5,
contract API_INTEGRATION_CONTRACT.md §17).

/public/* : no account, the public company's session (get_public_db).
Others    : signed in, the account's company (tenancy + RLS). The company and
            the acting user always come from the token, never from the request.
Moderation: ADMIN acts; STAFF reads its branch queue (assumption SOC-A1).
"""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps.auth import get_current_user, require_roles
from app.api.deps.db import get_db
from app.api.deps.tenant import get_public_db
from app.models.user import User
from app.schemas.social import (
    CommentEdit, CommentIn, CommentOut, CommentPage, FeedFilters, FeedPage, FeedStatus, HideIn, ModerationResult,
    MyComment, NotificationOut, NotificationPage, OperatorProfile, ReportIn, ReportOut, ReportStatus, Toggle, TripPost,
    UnreadCount,
)
from app.services.social import feed, interactions, notify

router = APIRouter()
ADMIN = require_roles("ADMIN")
MODERATORS = require_roles("ADMIN", "STAFF")


def _feed_args(status: Optional[list[FeedStatus]] = Query(None), route_id: Optional[UUID] = None,
               vehicle_type: Optional[str] = Query(None, max_length=100), skip: int = Query(0, ge=0),
               limit: int = Query(20, ge=1, le=50)) -> dict:
    return {"statuses": status, "route_id": route_id, "vehicle_type": vehicle_type, "skip": skip, "limit": limit}


# ---- public ---------------------------------------------------------------------
@router.get("/public/feed", response_model=FeedPage)
def public_feed(args: dict = Depends(_feed_args), db: Session = Depends(get_public_db)):
    return feed.feed(db, **args)


@router.get("/public/filters", response_model=FeedFilters)
def public_filters(db: Session = Depends(get_public_db)):
    return feed.filters(db)


@router.get("/public/trips/{trip_id}", response_model=TripPost)
def public_trip(trip_id: UUID, db: Session = Depends(get_public_db)):
    return feed.trip_post(db, trip_id)


@router.get("/public/trips/{trip_id}/comments", response_model=CommentPage)
def public_comments(trip_id: UUID, skip: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=50),
                    db: Session = Depends(get_public_db)):
    return interactions.list_comments(db, trip_id, viewer=None, skip=skip, limit=limit)


@router.get("/public/operator", response_model=OperatorProfile)
def public_operator(db: Session = Depends(get_public_db)):
    return interactions.operator_profile(db)


# ---- signed in: feed and trips ----------------------------------------------------
@router.get("/feed", response_model=FeedPage)
def my_feed(args: dict = Depends(_feed_args), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return feed.feed(db, **args, viewer=user)


@router.get("/filters", response_model=FeedFilters)
def my_filters(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return feed.filters(db)


@router.get("/trips/{trip_id}", response_model=TripPost)
def trip(trip_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return feed.trip_post(db, trip_id, viewer=user)


@router.put("/trips/{trip_id}/like", response_model=Toggle)
def like(trip_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interactions.like(db, user, trip_id, True)


@router.delete("/trips/{trip_id}/like", response_model=Toggle)
def unlike(trip_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interactions.like(db, user, trip_id, False)


@router.put("/trips/{trip_id}/save", response_model=Toggle)
def save(trip_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interactions.save(db, user, trip_id, True)


@router.delete("/trips/{trip_id}/save", response_model=Toggle)
def unsave(trip_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interactions.save(db, user, trip_id, False)


@router.get("/me/saved", response_model=list[TripPost])
def my_saved(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return feed.posts_by_ids(db, interactions.saved_trip_ids(db, user), user)


# ---- comments ------------------------------------------------------------------
@router.get("/trips/{trip_id}/comments", response_model=CommentPage)
def comments(trip_id: UUID, skip: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=50),
             db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interactions.list_comments(db, trip_id, viewer=user, skip=skip, limit=limit)


@router.post("/trips/{trip_id}/comments", response_model=CommentOut, status_code=201)
def create_comment(trip_id: UUID, data: CommentIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interactions.create_comment(db, user, trip_id, data.body, data.parent_id)


@router.patch("/comments/{comment_id}", response_model=CommentOut)
def edit_comment(comment_id: UUID, data: CommentEdit, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interactions.edit_comment(db, user, comment_id, data.body)


@router.delete("/comments/{comment_id}", status_code=204)
def delete_comment(comment_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    interactions.delete_comment(db, user, comment_id)
    return Response(status_code=204)


@router.get("/me/comments", response_model=list[MyComment])
def my_comments(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interactions.my_comments(db, user)


@router.post("/comments/{comment_id}/report", status_code=201)
def report(comment_id: UUID, data: ReportIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interactions.report(db, user, comment_id, data.reason, data.note)


# ---- moderation ---------------------------------------------------------------
@router.get("/moderation/reports", response_model=list[ReportOut])
def reports(status: Optional[ReportStatus] = None, db: Session = Depends(get_db), user: User = Depends(MODERATORS)):
    return interactions.list_reports(db, user, status)


@router.post("/moderation/comments/{comment_id}/hide", response_model=ModerationResult)
def hide(comment_id: UUID, data: HideIn, db: Session = Depends(get_db), user: User = Depends(ADMIN)):
    return interactions.hide(db, user, comment_id, data.reason)


@router.post("/moderation/comments/{comment_id}/unhide", response_model=ModerationResult)
def unhide(comment_id: UUID, db: Session = Depends(get_db), user: User = Depends(ADMIN)):
    return interactions.unhide(db, user, comment_id)


@router.post("/moderation/reports/{report_id}/dismiss", response_model=ModerationResult)
def dismiss(report_id: UUID, db: Session = Depends(get_db), user: User = Depends(ADMIN)):
    return interactions.dismiss_report(db, user, report_id)


# ---- operator -----------------------------------------------------------------
@router.get("/operator", response_model=OperatorProfile)
def operator(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interactions.operator_profile(db, viewer=user)


@router.put("/operator/follow", response_model=Toggle)
def follow(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interactions.follow(db, user, True)


@router.delete("/operator/follow", response_model=Toggle)
def unfollow(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return interactions.follow(db, user, False)


# ---- notifications ---------------------------------------------------------------
@router.get("/notifications", response_model=NotificationPage)
def notifications(unread_only: bool = False, skip: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100),
                  db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return notify.list_mine(db, user, unread_only=unread_only, skip=skip, limit=limit)


@router.get("/notifications/unread-count", response_model=UnreadCount)
def unread(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return {"unread": notify.unread_count(db, user)}


@router.post("/notifications/read-all")
def read_all(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return {"updated": notify.mark_all_read(db, user)}


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def read(notification_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return notify.mark_read(db, user, notification_id)
