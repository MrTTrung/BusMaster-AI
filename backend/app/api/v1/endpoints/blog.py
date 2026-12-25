"""Blog (SM-F1). Roles here; workflow in app/services/blog.

Public: published posts and active categories (public company).
Authors (ADMIN, STAFF, DRIVER): own posts, submit. ADMIN/STAFF: categories,
review queue, approve/reject. ADMIN: take a published post down.
Any signed-in user: bookmarks of published posts.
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
from app.schemas.blog import (
    CategoryIn, CategoryResponse, PostIn, PostResponse, PostStatus, PublicPost, PublicPostDetail, ReasonIn,
)
from app.services import blog as service
from app.services.social import network

router = APIRouter()
AUTHOR = require_roles("ADMIN", "STAFF", "DRIVER")
STAFF = require_roles("ADMIN", "STAFF")
ADMIN = require_roles("ADMIN")


# ---- public ---------------------------------------------------------------------
@router.get("/public/categories", response_model=list[CategoryResponse])
def public_categories(db: Session = Depends(get_public_db)):
    if net := network.companies(db):
        return network.categories(net)
    return service.categories(db, active_only=True)


@router.get("/public/posts", response_model=list[PublicPost])
def public_posts(category_id: Optional[UUID] = None, q: Optional[str] = Query(None, max_length=100),
                 db: Session = Depends(get_public_db)):
    if net := network.companies(db):
        return network.journal(net, category_id=category_id, q=q)
    return service.public_posts(db, category_id=category_id, q=q)


@router.get("/public/posts/{post_id}", response_model=PublicPostDetail)
def public_post(post_id: UUID, db: Session = Depends(get_public_db)):
    if net := network.companies(db):
        return network.article(net, post_id)
    return service.public_post(db, post_id)


# ---- bookmarks ------------------------------------------------------------------
@router.get("/bookmarks", response_model=list[PublicPost])
def bookmarks(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.bookmarks(db, user)


@router.put("/bookmarks/{post_id}", status_code=204)
def add_bookmark(post_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service.bookmark(db, user, post_id)
    return Response(status_code=204)


@router.delete("/bookmarks/{post_id}", status_code=204)
def remove_bookmark(post_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    service.unbookmark(db, user, post_id)
    return Response(status_code=204)


# ---- categories -----------------------------------------------------------------
@router.get("/categories", response_model=list[CategoryResponse])
def categories(db: Session = Depends(get_db), user: User = Depends(AUTHOR)):
    return service.categories(db, active_only=False)


@router.post("/categories", response_model=CategoryResponse, status_code=201)
def create_category(data: CategoryIn, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return service.save_category(db, user, data.model_dump())


@router.put("/categories/{category_id}", response_model=CategoryResponse)
def update_category(category_id: UUID, data: CategoryIn, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return service.save_category(db, user, data.model_dump(), category_id)


# ---- posts ----------------------------------------------------------------------
@router.get("/posts/mine", response_model=list[PostResponse])
def my_posts(db: Session = Depends(get_db), user: User = Depends(AUTHOR)):
    return [service.view(db, p) for p in service.mine(db, user)]


@router.get("/posts", response_model=list[PostResponse])
def posts(status: Optional[PostStatus] = None, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return [service.view(db, p) for p in service.list_posts(db, status)]


@router.post("/posts", response_model=PostResponse, status_code=201)
def create_post(data: PostIn, db: Session = Depends(get_db), user: User = Depends(AUTHOR)):
    return service.view(db, service.create(db, user, data.model_dump()))


@router.get("/posts/{post_id}", response_model=PostResponse)
def get_post(post_id: UUID, db: Session = Depends(get_db), user: User = Depends(AUTHOR)):
    return service.view(db, service.get_for(db, user, post_id))


@router.put("/posts/{post_id}", response_model=PostResponse)
def update_post(post_id: UUID, data: PostIn, db: Session = Depends(get_db), user: User = Depends(AUTHOR)):
    return service.view(db, service.update(db, user, post_id, data.model_dump()))


@router.post("/posts/{post_id}/submit", response_model=PostResponse)
def submit_post(post_id: UUID, db: Session = Depends(get_db), user: User = Depends(AUTHOR)):
    return service.view(db, service.submit(db, user, post_id))


@router.post("/posts/{post_id}/approve", response_model=PostResponse)
def approve_post(post_id: UUID, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return service.view(db, service.review(db, user, post_id, True, None))


@router.post("/posts/{post_id}/reject", response_model=PostResponse)
def reject_post(post_id: UUID, data: ReasonIn, db: Session = Depends(get_db), user: User = Depends(STAFF)):
    return service.view(db, service.review(db, user, post_id, False, data.reason))


@router.post("/posts/{post_id}/take-down", response_model=PostResponse)
def take_down_post(post_id: UUID, data: ReasonIn, db: Session = Depends(get_db), user: User = Depends(ADMIN)):
    return service.view(db, service.take_down(db, user, post_id, data.reason))
