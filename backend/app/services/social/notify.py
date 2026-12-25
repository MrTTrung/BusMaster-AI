"""In-app notifications (SOC-6). Only real events create them, inside the
transaction of the event itself: the stage_* helpers add rows and never
commit, so a failed event leaves no notification behind. No SMS, e-mail or
push (Q-05). Readers see their own notifications only.

Events (SOCIAL_MOBILITY_SPEC.md §6):
- trip opened for booking   -> followers of the operator
- trip started / completed / cancelled -> customers holding a booking that is
  not cancelled, and users who saved the trip
- the vehicle left the stop before a customer's pickup -> that customer
- a reply to a comment      -> the parent comment's author
- a Journal post published for the first time -> followers of the operator
"""

from __future__ import annotations

import uuid
from typing import Iterable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.mobility import RideBooking, RideTrip
from app.models.social import Notification, OperatorFollow, TripSave
from app.models.user import User
from app.services.mobility.common import commit, fail, not_found, now
from app.services.mobility.public import BUSINESS_TZ  # D-09

TRIP_STATUS_TEXT = {
    "IN_PROGRESS": ("trip.started", "Chuyến {route} đã bắt đầu", "Xe đã khởi hành. Theo dõi hành trình trong vé của bạn."),
    "COMPLETED": ("trip.completed", "Chuyến {route} đã hoàn thành", "Cảm ơn bạn đã đi cùng nhà xe."),
    "CANCELLED": ("trip.cancelled", "Chuyến {route} đã bị hủy", "Nhà xe đã hủy chuyến này."),
}


def _add(db: Session, user_ids: Iterable[uuid.UUID], *, kind: str, title: str, body: Optional[str] = None,
         link: Optional[str] = None, trip_id: Optional[uuid.UUID] = None, comment_id: Optional[uuid.UUID] = None,
         exclude: Optional[uuid.UUID] = None) -> int:
    targets = {u for u in user_ids if u is not None and u != exclude}
    db.add_all(Notification(user_id=u, kind=kind, title=title[:200], body=(body or None) and body[:500], link=link,
                            ride_trip_id=trip_id, comment_id=comment_id) for u in targets)
    return len(targets)


def _followers(db: Session) -> list[uuid.UUID]:
    return [r[0] for r in db.query(OperatorFollow.user_id).all()]


def stage_trip_status(db: Session, trip: RideTrip, status: str, actor: Optional[User] = None) -> int:
    route = trip.route.name if trip.route is not None else ""
    link = f"/trips/{trip.id}"
    if status == "OPEN":
        return _add(db, _followers(db), kind="trip.opened", title=f"Chuyến mới: {route}",
                    body=f"Nhà xe vừa mở bán chuyến khởi hành {trip.departure_time.astimezone(BUSINESS_TZ):%H:%M %d/%m}.",
                    link=link, trip_id=trip.id, exclude=actor.id if actor else None)
    if status not in TRIP_STATUS_TEXT:
        return 0
    kind, title, body = TRIP_STATUS_TEXT[status]
    holders = [r[0] for r in (db.query(Customer.user_id).join(RideBooking, RideBooking.customer_id == Customer.id)
                              .filter(RideBooking.ride_trip_id == trip.id,
                                      RideBooking.status.notin_(("CANCELLED", "NO_SHOW"))).distinct())]
    savers = [r[0] for r in db.query(TripSave.user_id).filter(TripSave.ride_trip_id == trip.id)]
    return _add(db, [*holders, *savers], kind=kind, title=title.format(route=route), body=body, link=link,
                trip_id=trip.id, exclude=actor.id if actor else None)


def stage_departed(db: Session, trip: RideTrip, stop_order: int, stop_name: str) -> int:
    """The vehicle left stop k: customers picked up at stop k+1 are next (SOC-Q7: event, no distance guess)."""
    users = [r[0] for r in (db.query(Customer.user_id).join(RideBooking, RideBooking.customer_id == Customer.id)
                            .filter(RideBooking.ride_trip_id == trip.id, RideBooking.status == "BOOKED",
                                    RideBooking.pickup_order == stop_order + 1).distinct())]
    return _add(db, users, kind="trip.approaching_pickup", title="Xe sắp đến điểm đón của bạn",
                body=f"Xe đã rời {stop_name}. Điểm kế tiếp là điểm đón của bạn; hãy có mặt tại điểm dừng đã duyệt.",
                link="/my-rides", trip_id=trip.id)


def stage_reply(db: Session, parent_author_id: uuid.UUID, replier: User, trip_id: uuid.UUID, comment_id: uuid.UUID) -> int:
    return _add(db, [parent_author_id], kind="comment.reply", title="Có người trả lời bình luận của bạn",
                link=f"/trips/{trip_id}#comment-{comment_id}", trip_id=trip_id, comment_id=comment_id, exclude=replier.id)


def stage_journal_post(db: Session, post_id: uuid.UUID, title: str, actor: Optional[User] = None) -> int:
    return _add(db, _followers(db), kind="journal.published", title=f"Bài mới trên Journal: {title}",
                link=f"/blog/{post_id}", exclude=actor.id if actor else None)


# ---- reading ------------------------------------------------------------------
def list_mine(db: Session, user: User, *, unread_only: bool, skip: int, limit: int) -> dict:
    query = db.query(Notification).filter(Notification.user_id == user.id)
    if unread_only:
        query = query.filter(Notification.read_at.is_(None))
    total = query.count()
    limit = max(1, min(limit, 100))
    rows = query.order_by(Notification.created_at.desc(), Notification.id).offset(max(0, skip)).limit(limit).all()
    return {"items": rows, "total": total, "skip": max(0, skip), "limit": limit}


def unread_count(db: Session, user: User) -> int:
    return int(db.query(func.count()).select_from(Notification)
               .filter(Notification.user_id == user.id, Notification.read_at.is_(None)).scalar() or 0)


def mark_read(db: Session, user: User, notification_id: uuid.UUID) -> Notification:
    row = db.query(Notification).filter(Notification.id == notification_id, Notification.user_id == user.id).first()
    if row is None:  # someone else's notification behaves as unknown
        raise fail(db, not_found("Notification"))
    if row.read_at is None:
        row.read_at = now()
        commit(db)
    return row


def mark_all_read(db: Session, user: User) -> int:
    n = (db.query(Notification).filter(Notification.user_id == user.id, Notification.read_at.is_(None))
         .update({Notification.read_at: now()}, synchronize_session=False))
    commit(db)
    return n
