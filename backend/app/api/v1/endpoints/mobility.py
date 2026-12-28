"""Shared Ride API (Smart Mobility Phase B). Contract: API_INTEGRATION_CONTRACT.md §16.

Roles are checked here; branch scope (ADMIN all branches, STAFF its branch),
ownership (CUSTOMER its bookings, DRIVER its trips) and every business rule
are enforced in app/services/mobility. Company isolation: tenancy + RLS.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.api.deps.tenant import get_public_db
from app.models.user import User
from app.schemas.mobility import (
    DriverTripResponse, FareResponse, FaresReplace, GuestBookingCreate, GuestBookingLookup, GuestBookingResponse, LiveTripResponse, LocationAck, LocationIn, MobilitySettings, MobilitySettingsUpdate, OptionalReasonIn,
    PublicStop, PublicTrip, ReasonIn, RideBookingCreate, RideBookingResponse, RideTripCreate, RideTripResponse,
    RideTripUpdate, RouteCreate, RouteResponse, RouteStopsReplace, RouteUpdate, StopCreate, StopResponse,
    StopStatusUpdate, StopUpdate,
)
from app.services.mobility import bookings, guest, live, public, routes, stops, trips
from app.services.mobility.views import booking_views, route_view, trip_view

router = APIRouter()
STAFF = require_roles("ADMIN", "STAFF")
ADMIN = require_roles("ADMIN")
DRIVER = require_roles("DRIVER")
BOOKERS = require_roles("ADMIN", "STAFF", "CUSTOMER")
Page = dict


def _page(result: dict, items: list) -> Page:
    return {"items": items, "total": result["total"], "skip": result["skip"], "limit": result["limit"]}


def _staff(user: User) -> bool:
    return user.role in ("ADMIN", "STAFF")


# ---- stops --------------------------------------------------------------------
@router.get("/stops")
def list_stops(db: Session = Depends(get_db), user: User = Depends(STAFF),
               status: Optional[Literal["PENDING_APPROVAL", "APPROVED", "INACTIVE"]] = None,
               branch_id: Optional[UUID] = None, search: Optional[str] = Query(None, max_length=100),
               skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=500)) -> Page:
    result = stops.list_stops(db, user, status=status, branch_id=branch_id, search=search, skip=skip, limit=limit)
    return _page(result, [StopResponse.model_validate(s) for s in result["items"]])


@router.post("/stops", response_model=StopResponse, status_code=201)
def create_stop(data: StopCreate, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return stops.create_stop(db, user, data)


@router.get("/stops/{stop_id}", response_model=StopResponse)
def get_stop(stop_id: UUID, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return stops.get_stop(db, user, stop_id)


@router.patch("/stops/{stop_id}", response_model=StopResponse)
def update_stop(stop_id: UUID, data: StopUpdate, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return stops.update_stop(db, user, stop_id, data)


@router.patch("/stops/{stop_id}/status", response_model=StopResponse)
def set_stop_status(stop_id: UUID, data: StopStatusUpdate, db: Session = Depends(get_db),
                    user: User = Depends(ADMIN)):
    return stops.set_stop_status(db, user, stop_id, data.status, data.basis())


# ---- routes and fares ------------------------------------------------------------
@router.get("/routes")
def list_routes(db: Session = Depends(get_db), user: User = Depends(STAFF), is_active: Optional[bool] = None,
                search: Optional[str] = Query(None, max_length=100),
                skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)) -> Page:
    result = routes.list_routes(db, user, is_active=is_active, search=search, skip=skip, limit=limit)
    return _page(result, [RouteResponse.model_validate(route_view(r)) for r in result["items"]])


@router.post("/routes", response_model=RouteResponse, status_code=201)
def create_route(data: RouteCreate, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return route_view(routes.create_route(db, user, data))


@router.get("/routes/{route_id}", response_model=RouteResponse)
def get_route(route_id: UUID, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return route_view(routes.get_route(db, user, route_id))


@router.patch("/routes/{route_id}", response_model=RouteResponse)
def update_route(route_id: UUID, data: RouteUpdate, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return route_view(routes.update_route(db, user, route_id, data))


@router.put("/routes/{route_id}/stops", response_model=RouteResponse)
def replace_route_stops(route_id: UUID, data: RouteStopsReplace, db: Session = Depends(get_db),
                        user: User = Depends(STAFF)):
    return route_view(routes.replace_route_stops(db, user, route_id, data.stops))


@router.get("/routes/{route_id}/fares", response_model=list[FareResponse])
def list_fares(route_id: UUID, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return routes.list_fares(db, user, route_id)


@router.put("/routes/{route_id}/fares", response_model=list[FareResponse])
def replace_fares(route_id: UUID, data: FaresReplace, db: Session = Depends(get_db), user: User = Depends(ADMIN)):
    return routes.replace_fares(db, user, route_id, data.fares)


# ---- trips (operations) -------------------------------------------------------
@router.get("/trips")
def list_trips(db: Session = Depends(get_db), user: User = Depends(STAFF),
               status: Optional[Literal["SCHEDULED", "OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED"]] = None,
               route_id: Optional[UUID] = None, date_from: Optional[datetime] = None,
               date_to: Optional[datetime] = None,
               skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)) -> Page:
    result = trips.list_trips(db, user, status=status, route_id=route_id, date_from=date_from, date_to=date_to,
                              skip=skip, limit=limit)
    return _page(result, [RideTripResponse.model_validate(trip_view(db, t)) for t in result["items"]])


@router.post("/trips", response_model=RideTripResponse, status_code=201)
def create_trip(data: RideTripCreate, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return trip_view(db, trips.create_trip(db, user, data))


@router.get("/trips/{trip_id}", response_model=RideTripResponse)
def get_trip(trip_id: UUID, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return trip_view(db, trips.get_trip(db, user, trip_id))


@router.patch("/trips/{trip_id}", response_model=RideTripResponse)
def update_trip(trip_id: UUID, data: RideTripUpdate, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return trip_view(db, trips.update_trip(db, user, trip_id, data))


@router.post("/trips/{trip_id}/open", response_model=RideTripResponse)
def open_trip(trip_id: UUID, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return trip_view(db, trips.open_trip(db, user, trip_id))


@router.post("/trips/{trip_id}/cancel", response_model=RideTripResponse)
def cancel_trip(trip_id: UUID, data: ReasonIn, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return trip_view(db, trips.cancel_trip(db, user, trip_id, data.reason))


@router.get("/trips/{trip_id}/bookings", response_model=list[RideBookingResponse])
def trip_bookings(trip_id: UUID, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return booking_views(db, bookings.staff_trip_bookings(db, user, trip_id), guest_contact=True)


# ---- bookings --------------------------------------------------------------------
@router.post("/bookings", response_model=RideBookingResponse, status_code=201)
def create_booking(data: RideBookingCreate, db: Session = Depends(get_db), user: User = Depends(BOOKERS)):
    return booking_views(db, [bookings.create_booking(db, user, data)])[0]


@router.get("/bookings")
def list_bookings(db: Session = Depends(get_db), user: User = Depends(BOOKERS), trip_id: Optional[UUID] = None,
                  status: Optional[Literal["BOOKED", "BOARDED", "COMPLETED", "CANCELLED", "NO_SHOW"]] = None,
                  skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)) -> Page:
    result = bookings.list_bookings(db, user, trip_id=trip_id, status=status, skip=skip, limit=limit)
    return _page(result, [RideBookingResponse.model_validate(v) for v in
                          booking_views(db, result["items"], guest_contact=_staff(user))])


@router.get("/bookings/{booking_id}", response_model=RideBookingResponse)
def get_booking(booking_id: UUID, db: Session = Depends(get_db), user: User = Depends(BOOKERS)):
    return booking_views(db, [bookings.get_booking(db, user, booking_id)], guest_contact=_staff(user))[0]


@router.post("/bookings/{booking_id}/cancel", response_model=RideBookingResponse)
def cancel_booking(booking_id: UUID, data: OptionalReasonIn, db: Session = Depends(get_db),
                   user: User = Depends(BOOKERS)):
    return booking_views(db, [bookings.cancel_booking(db, user, booking_id, data.reason)],
                         guest_contact=_staff(user))[0]


# ---- driver ---------------------------------------------------------------------
@router.get("/driver/trips", response_model=list[RideTripResponse])
def driver_trips(db: Session = Depends(get_db), user: User = Depends(DRIVER), include_finished: bool = False):
    return [trip_view(db, t) for t in trips.list_driver_trips(db, user, include_finished=include_finished)]


@router.get("/driver/trips/{trip_id}", response_model=DriverTripResponse)
def driver_trip(trip_id: UUID, db: Session = Depends(get_db), user: User = Depends(DRIVER)):
    trip = trips.driver_trip(db, user, trip_id)
    return {"trip": trip_view(db, trip), "manifest": bookings.manifest(db, trip)}


@router.post("/driver/trips/{trip_id}/start", response_model=RideTripResponse)
def start_trip(trip_id: UUID, db: Session = Depends(get_db), user: User = Depends(DRIVER)):
    return trip_view(db, trips.start_trip(db, user, trip_id))


@router.post("/driver/trips/{trip_id}/complete", response_model=RideTripResponse)
def complete_trip(trip_id: UUID, db: Session = Depends(get_db), user: User = Depends(DRIVER)):
    return trip_view(db, trips.complete_trip(db, user, trip_id))


@router.post("/driver/bookings/{booking_id}/{action}", response_model=RideBookingResponse)
def driver_booking_action(booking_id: UUID, action: Literal["board", "alight", "no-show"],
                          db: Session = Depends(get_db), user: User = Depends(DRIVER)):
    booking = bookings.driver_transition(db, user, booking_id, action.replace("-", "_"))
    return booking_views(db, [booking])[0]


# ---- live trip (Phase C) ------------------------------------------------------
@router.post("/driver/trips/{trip_id}/locations", response_model=LocationAck, status_code=201)
def report_location(trip_id: UUID, data: LocationIn, db: Session = Depends(get_db), user: User = Depends(DRIVER)):
    row = live.report_location(db, user, trip_id, data)
    return {"recorded_at": row.recorded_at, "received_at": row.received_at}


@router.post("/driver/trips/{trip_id}/stops/{stop_order}/{event}", response_model=RideTripResponse)
def stop_event(trip_id: UUID, stop_order: int, event: Literal["arrive", "depart"],
               db: Session = Depends(get_db), user: User = Depends(DRIVER)):
    return trip_view(db, live.stop_event(db, user, trip_id, stop_order, event))


@router.get("/bookings/{booking_id}/live", response_model=LiveTripResponse)
def booking_live(booking_id: UUID, db: Session = Depends(get_db), user: User = Depends(BOOKERS)):
    return live.customer_live(db, user, booking_id)


@router.get("/trips/{trip_id}/live", response_model=LiveTripResponse)
def trip_live(trip_id: UUID, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return live.staff_live(db, user, trip_id)


# ---- company settings -------------------------------------------------------
@router.get("/settings", response_model=MobilitySettings)
def get_settings(db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return public.get_settings(db, user.organization_id)


@router.put("/settings", response_model=MobilitySettings)
def update_settings(data: MobilitySettingsUpdate, db: Session = Depends(get_db), user: User = Depends(ADMIN)):
    return public.update_settings(db, user, user.organization_id, data.ride_customer_cancel_cutoff_minutes)


# ---- public (no account) -------------------------------------------------------
@router.get("/public/stops", response_model=list[PublicStop])
def public_stops(db: Session = Depends(get_public_db), search: Optional[str] = Query(None, max_length=100)):
    return [PublicStop.model_validate(s, from_attributes=True) for s in public.public_stops(db, search)]


@router.get("/public/trips", response_model=list[PublicTrip])
def public_trips(from_stop_id: UUID, to_stop_id: UUID, on: Optional[date] = None,
                 db: Session = Depends(get_public_db)):
    return public.search_trips(db, from_stop_id, to_stop_id, on)


def _peer(request: Request) -> str:  # X-Forwarded-For only through the trusted proxy (uvicorn setting)
    return request.client.host if request.client else "unknown"


@router.post("/public/bookings", response_model=GuestBookingResponse, status_code=201)
def guest_booking(data: GuestBookingCreate, request: Request, response: Response, db: Session = Depends(get_public_db)):
    response.headers["Cache-Control"] = "no-store"
    return guest.create(db, data, _peer(request))


@router.post("/public/bookings/lookup", response_model=GuestBookingResponse)  # POST: no phone number in a URL or log
def guest_booking_lookup(data: GuestBookingLookup, request: Request, response: Response,
                         db: Session = Depends(get_public_db)):
    response.headers["Cache-Control"] = "no-store"
    return guest.lookup(db, data, _peer(request))
