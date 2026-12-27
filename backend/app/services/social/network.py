"""DEMO network: one read-only site over several DEMO companies.

A real site shows one company (SM-02, BR-18); showing several is the open
decision SOC-Q1 and is NOT implemented here. This module only serves the demo:

- off unless DEMO_NETWORK_ORGANIZATION_CODES is set, and always off on a
  production deployment;
- the list of companies is server configuration, never a request value, and
  a listed company that is not a demo one is ignored;
- active only when the session's own company is in the list, so a real
  company neither shows nor sees demo data;
- every company is read in its own session with its own tenant context, so
  row-level security applies as usual. Nothing here writes;
- a request holds one database connection at a time (SMV-7): companies() gives
  the request's own back first, and the companies are read one after another.
"""

from __future__ import annotations

import uuid
from contextlib import contextmanager
from typing import Callable, Iterator, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.tenancy import clear_organization, current_organization, organization_id_for_code, set_organization
from app.db.session import SessionLocal
from app.models.blog import BlogCategory
from app.models.organization import Organization
from app.models.user import User
from app.services import blog, showcase
from app.services.mobility.common import not_found
from app.services.social import demo_dataset, feed, interactions

Company = tuple[uuid.UUID, str]


@contextmanager
def _scoped(organization_id: uuid.UUID) -> Iterator[Session]:
    with SessionLocal() as db:
        clear_organization(db)
        set_organization(db, organization_id)
        yield db


def companies(db: Session) -> list[Company]:
    """The demo companies this session may read, or [] when the network does not apply.

    When it applies, the caller answers through _scoped() sessions, so `db` is closed here: its
    connection returns to the pool. Keeping it while asking for a second one let about fifteen
    simultaneous requests take the whole pool and wait for each other until the timeout (SMV-7).
    Objects read before (the signed-in user) stay readable, but are detached.
    """
    codes = [c.strip().lower() for c in settings.DEMO_NETWORK_ORGANIZATION_CODES.split(",") if c.strip()]
    if not codes or not settings.demo_allowed:
        return []
    own = db.get(Organization, current_organization(db))
    if own is None or not own.is_demo or own.code not in codes:
        return []
    listed = [(organization_id_for_code(db, code), code) for code in dict.fromkeys(codes)]
    db.close()
    found = []
    for organization_id, code in listed:
        if organization_id is None:
            continue
        with _scoped(organization_id) as s:
            if s.get(Organization, organization_id).is_demo:
                found.append((organization_id, code))
    return found


def _first(net: list[Company], read: Callable[[Session, uuid.UUID], dict]) -> dict:
    """The answer of the company that has the record; the usual 404 when none has."""
    missing: Optional[HTTPException] = None
    for organization_id, _ in net:
        with _scoped(organization_id) as db:
            try:
                return read(db, organization_id)
            except HTTPException as exc:
                if exc.status_code != 404:
                    raise
                missing = exc
    raise missing or not_found("Record")


def _own(viewer: Optional[User], organization_id: uuid.UUID) -> Optional[User]:
    return viewer if viewer is not None and viewer.organization_id == organization_id else None


def _mark(items: list[dict], viewer: Optional[User], organization_id: uuid.UUID) -> list[dict]:
    # An account belongs to one company, so it can only act on that company's trips.
    interactive = viewer is None or viewer.organization_id == organization_id
    return [{**p, "interactive": interactive} for p in items]


# ---- trips ----------------------------------------------------------------------
def trip_feed(net: list[Company], *, statuses, route_id, vehicle_type, driver_id=None, skip: int, limit: int,
              operator: Optional[str] = None, viewer: Optional[User] = None) -> dict:
    keys = []
    for organization_id, slug in net:
        if operator and slug != operator:
            continue
        with _scoped(organization_id) as db:
            keys += [(key, organization_id, trip_id) for key, trip_id in
                     feed.sort_keys(db, statuses=statuses, route_id=route_id, vehicle_type=vehicle_type, driver_id=driver_id)]
    keys.sort(key=lambda k: (k[0], str(k[2])))
    page = keys[skip:skip + limit]
    found = {}
    for organization_id in dict.fromkeys(k[1] for k in page):
        with _scoped(organization_id) as db:
            posts = feed.posts_by_ids(db, [k[2] for k in page if k[1] == organization_id], _own(viewer, organization_id))
            found.update({p["id"]: p for p in _mark(posts, viewer, organization_id)})
    return {"items": [found[k[2]] for k in page if k[2] in found], "total": len(keys), "skip": skip, "limit": limit}


def trip(net: list[Company], trip_id: uuid.UUID, viewer: Optional[User] = None) -> dict:
    return _first(net, lambda db, org: _mark([feed.trip_post(db, trip_id, _own(viewer, org))], viewer, org)[0])


def comments(net: list[Company], trip_id: uuid.UUID, *, viewer: Optional[User], skip: int, limit: int) -> dict:
    return _first(net, lambda db, org: interactions.list_comments(db, trip_id, viewer=_own(viewer, org), skip=skip, limit=limit))


def filters(net: list[Company]) -> dict:
    routes, types, operators = [], set(), []
    for organization_id, slug in net:
        with _scoped(organization_id) as db:
            f = feed.filters(db)
            routes += f["routes"]
            types |= set(f["vehicle_types"])
            operators.append({"slug": slug, "name": db.get(Organization, organization_id).name})
    return {"routes": sorted(routes, key=lambda r: r["name"]), "vehicle_types": sorted(types), "operators": operators}


# ---- operators and members ----------------------------------------------------------
def operators(net: list[Company], viewer: Optional[User] = None) -> list[dict]:
    out = []
    for organization_id, _ in net:
        with _scoped(organization_id) as db:
            out.append(interactions.operator_profile(db, _own(viewer, organization_id)))
    return out


def operator(net: list[Company], slug: str, viewer: Optional[User] = None) -> dict:
    for organization_id, code in net:
        if code == slug:
            with _scoped(organization_id) as db:
                return {**interactions.operator_profile(db, _own(viewer, organization_id)),
                        "vehicles": showcase.vehicles(db, seats_min=None, vehicle_type=None, q=None),
                        "drivers": showcase.drivers(db)}
    raise not_found("Operator")


def members(net: list[Company]) -> list[dict]:
    """Cards of the seeded, fictional accounts only. An account registered by a
    person is never listed (public customer profiles are SOC-Q6, open)."""
    out = []
    for organization_id, slug in net:
        op = demo_dataset.BY_SLUG.get(slug)
        if op is None:
            continue
        known = {demo_dataset.email(op, p): p for p, _ in demo_dataset.people(op)}
        with _scoped(organization_id) as db:
            name = db.get(Organization, organization_id).name
            for u in db.query(User).filter(User.email.in_(known), User.is_active.is_(True)).order_by(User.created_at):
                p = known[u.email]
                out.append({"name": p.name, "role": u.role, "area": p.area, "bio": p.bio, "avatar": demo_dataset.avatar(u.email),
                            "operator": {"name": name, "slug": slug, "is_demo": True}, "joined_at": u.created_at})
    return out


# ---- showcase and Journal ------------------------------------------------------------
def vehicles(net: list[Company], **filters_) -> list[dict]:
    out = []
    for organization_id, _ in net:
        with _scoped(organization_id) as db:
            out += showcase.vehicles(db, **filters_)
    return sorted(out, key=lambda v: v["seat_capacity"])


def drivers(net: list[Company]) -> list[dict]:
    out = []
    for organization_id, _ in net:
        with _scoped(organization_id) as db:
            out += showcase.drivers(db)
    return out


def vehicle(net: list[Company], profile_id: uuid.UUID) -> dict:
    return _first(net, lambda db, _: showcase.vehicle(db, profile_id))


def driver(net: list[Company], profile_id: uuid.UUID) -> dict:
    return _first(net, lambda db, _: showcase.driver(db, profile_id))


def categories(net: list[Company]) -> list[dict]:
    """One entry per name; the id is the first company's and is resolved by name in journal()."""
    names: dict[str, dict] = {}
    for organization_id, _ in net:
        with _scoped(organization_id) as db:
            for c in blog.categories(db, active_only=True):
                names.setdefault(c.name, {"id": c.id, "name": c.name, "is_active": c.is_active})
    return sorted(names.values(), key=lambda c: c["name"])


def _article(db: Session, organization_id: uuid.UUID, slug: str, p: dict) -> dict:
    return {**p, "operator": {"name": db.get(Organization, organization_id).name, "slug": slug, "is_demo": True}}


def journal(net: list[Company], *, category_id: Optional[uuid.UUID], q: Optional[str]) -> list[dict]:
    name = None
    if category_id is not None:
        name = next((c["name"] for c in categories(net) if c["id"] == category_id), None)
        if name is None:
            return []
    out = []
    for organization_id, slug in net:
        with _scoped(organization_id) as db:
            local = None
            if name is not None:
                local = db.query(BlogCategory.id).filter(BlogCategory.name == name).scalar()
                if local is None:
                    continue
            out += [_article(db, organization_id, slug, p) for p in blog.public_posts(db, category_id=local, q=q)]
    return sorted(out, key=lambda p: p["published_at"], reverse=True)


def article(net: list[Company], post_id: uuid.UUID) -> dict:
    slugs = dict(net)
    return _first(net, lambda db, org: _article(db, org, slugs[org], blog.public_post(db, post_id)))
