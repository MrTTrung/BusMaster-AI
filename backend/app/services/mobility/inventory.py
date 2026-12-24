"""Segment seat inventory (SM-B5).

A trip with stops 0..n has segments 0..n-1 (segment k = stop k -> stop k+1).
A booking from stop p to stop d holds its seats on segments p..d-1, one
ride_seat_segments row per (seat, segment). The table's primary key
(ride_trip_id, seat_no, segment_order) is the database guarantee that a seat
is never sold twice on the same segment; seat numbers stay within
1..seat_capacity because only this module assigns them, under the trip row
lock taken by the caller.
"""

from __future__ import annotations

import uuid

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.mobility import RideSeatSegment


def occupied_seats(db: Session, trip_id: uuid.UUID, pickup_order: int, dropoff_order: int) -> set[int]:
    rows = (
        db.query(RideSeatSegment.seat_no)
        .filter(RideSeatSegment.ride_trip_id == trip_id,
                RideSeatSegment.segment_order >= pickup_order,
                RideSeatSegment.segment_order < dropoff_order)
        .distinct()
        .all()
    )
    return {r[0] for r in rows}


def free_seats(db: Session, trip_id: uuid.UUID, capacity: int, pickup_order: int, dropoff_order: int) -> list[int]:
    taken = occupied_seats(db, trip_id, pickup_order, dropoff_order)
    return [n for n in range(1, capacity + 1) if n not in taken]


def hold(db: Session, trip_id: uuid.UUID, booking_id: uuid.UUID, seats: list[int],
         pickup_order: int, dropoff_order: int) -> None:
    db.add_all(
        RideSeatSegment(ride_trip_id=trip_id, booking_id=booking_id, seat_no=seat, segment_order=segment)
        for seat in seats
        for segment in range(pickup_order, dropoff_order)
    )


def release(db: Session, booking_id: uuid.UUID) -> None:
    db.query(RideSeatSegment).filter(RideSeatSegment.booking_id == booking_id).delete(synchronize_session=False)


def seat_numbers(db: Session, booking_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[int]]:
    out: dict[uuid.UUID, list[int]] = {b: [] for b in booking_ids}
    if not booking_ids:
        return out
    rows = (db.query(RideSeatSegment.booking_id, RideSeatSegment.seat_no)
            .filter(RideSeatSegment.booking_id.in_(booking_ids)).distinct().all())
    for booking_id, seat in rows:
        out[booking_id].append(seat)
    return {k: sorted(v) for k, v in out.items()}


def max_load(db: Session, trip_id: uuid.UUID) -> int:
    """Most seats taken on any one segment."""
    sub = (db.query(func.count().label("n"))
           .filter(RideSeatSegment.ride_trip_id == trip_id)
           .group_by(RideSeatSegment.segment_order).subquery())
    return int(db.query(func.coalesce(func.max(sub.c.n), 0)).scalar() or 0)


def highest_seat(db: Session, trip_id: uuid.UUID) -> int:
    return int(db.query(func.coalesce(func.max(RideSeatSegment.seat_no), 0))
               .filter(RideSeatSegment.ride_trip_id == trip_id).scalar() or 0)
