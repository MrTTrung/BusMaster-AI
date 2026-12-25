"""Blog (Smart Mobility SM-F1, BR-25).

Workflow: DRAFT -> PENDING_REVIEW -> PUBLISHED or REJECTED.
- Authors: ADMIN, STAFF, DRIVER. Only the author edits and submits a post
  (assumption SM-Q11); every author goes through review.
- Editing a PUBLISHED post sends it back to PENDING_REVIEW; the published
  snapshot stays public until the new version is approved (as SM-04).
- ADMIN/STAFF approve (the content becomes the published snapshot) or reject
  with a reason (an earlier snapshot stays public).
- ADMIN can take a published post down (status REJECTED, snapshot removed).
- The public sees only the snapshot, without the author's identity.
The blog is company-wide, not branch-scoped (assumption SM-Q11).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.blog import BlogBookmark, BlogCategory, BlogPost
from app.models.user import User
from app.services import audit


def _error(db: Session, code: int, detail: str) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=code, detail=detail)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _role(user: User) -> str:
    return (user.role or "").upper()


def _commit(db: Session, conflict: str) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=conflict) from exc


# ---- categories ----------------------------------------------------------------
def categories(db: Session, *, active_only: bool) -> list[BlogCategory]:
    query = db.query(BlogCategory)
    if active_only:
        query = query.filter(BlogCategory.is_active.is_(True))
    return query.order_by(func.lower(BlogCategory.name)).all()


def save_category(db: Session, user: User, data: dict, category_id: Optional[uuid.UUID] = None) -> BlogCategory:
    if category_id is None:
        category = BlogCategory(**data)
        db.add(category)
        audit.stage(db, user, "blog_category.create", new_of=BlogCategory, after=lambda c: audit.snapshot(c, ("name", "is_active")))
    else:
        category = db.query(BlogCategory).filter(BlogCategory.id == category_id).with_for_update().first()
        if category is None:
            raise _error(db, status.HTTP_404_NOT_FOUND, "Category not found")
        before = audit.snapshot(category, ("name", "is_active"))
        for k, v in data.items():
            setattr(category, k, v)
        audit.stage(db, user, "blog_category.update", target=category, before=before, after=audit.snapshot(category, ("name", "is_active")))
    _commit(db, "A category with this name already exists")
    db.refresh(category)
    return category


def _category_usable(db: Session, category_id: Optional[uuid.UUID]) -> None:
    if category_id is None:
        return
    found = db.query(BlogCategory.id).filter(BlogCategory.id == category_id, BlogCategory.is_active.is_(True)).first()
    if found is None:
        raise _error(db, status.HTTP_422_UNPROCESSABLE_ENTITY, "Category not found or inactive")


# ---- posts (authors and reviewers) ----------------------------------------------
def content(p: BlogPost) -> dict:
    return {f: getattr(p, f) for f in BlogPost.CONTENT}


EDITOR_NOTE = "[[BIÊN TẬP:"  # editorial note (seeded drafts, SM-K); must be removed before review


def _refuse_editor_notes(db: Session, post: BlogPost) -> None:
    if any(EDITOR_NOTE in (getattr(post, f) or "") for f in ("title", "excerpt", "body")):
        raise _error(db, status.HTTP_422_UNPROCESSABLE_ENTITY,
                     "Remove the editorial notes [[BIÊN TẬP: ...]] before review")


def _snapshot(p: BlogPost) -> dict:
    return audit.snapshot(p, (*BlogPost.CONTENT, "status"))


def view(db: Session, p: BlogPost) -> dict:
    author = db.get(User, p.author_id)
    current = audit.snapshot(p, BlogPost.CONTENT)
    return {
        "id": p.id, "author_id": p.author_id, "author_name": (author.full_name if author else "") or "",
        "content": content(p), "status": p.status, "published": p.published, "published_at": p.published_at,
        "submitted_at": p.submitted_at, "reviewed_at": p.reviewed_at, "review_note": p.review_note,
        "has_unpublished_changes": p.published is not None and p.published != current, "updated_at": p.updated_at,
    }


def _get(db: Session, post_id: uuid.UUID, *, lock: bool = False) -> BlogPost:
    query = db.query(BlogPost).filter(BlogPost.id == post_id)
    post = (query.with_for_update() if lock else query).first()
    if post is None:
        raise _error(db, status.HTTP_404_NOT_FOUND, "Post not found")
    return post


def _own(db: Session, user: User, post_id: uuid.UUID) -> BlogPost:
    post = _get(db, post_id, lock=True)
    if post.author_id != user.id:  # 404, not 403: other authors' drafts are not revealed
        raise _error(db, status.HTTP_404_NOT_FOUND, "Post not found")
    return post


def get_for(db: Session, user: User, post_id: uuid.UUID) -> BlogPost:
    post = _get(db, post_id)
    if _role(user) == "DRIVER" and post.author_id != user.id:
        raise _error(db, status.HTTP_404_NOT_FOUND, "Post not found")
    return post


def mine(db: Session, user: User) -> list[BlogPost]:
    return db.query(BlogPost).filter(BlogPost.author_id == user.id).order_by(BlogPost.updated_at.desc()).limit(500).all()


def list_posts(db: Session, post_status: Optional[str]) -> list[BlogPost]:
    query = db.query(BlogPost)
    if post_status:
        query = query.filter(BlogPost.status == post_status)
    return query.order_by(BlogPost.updated_at.desc()).limit(500).all()


def create(db: Session, user: User, data: dict, audit_extra: Optional[dict] = None) -> BlogPost:
    _category_usable(db, data.get("category_id"))
    post = BlogPost(author_id=user.id, status="DRAFT", **data)
    db.add(post)
    audit.stage(db, user, "blog_post.create", new_of=BlogPost, after=_snapshot, **(audit_extra or {}))
    _commit(db, "Post could not be saved, retry")
    db.refresh(post)
    return post


def update(db: Session, user: User, post_id: uuid.UUID, data: dict) -> BlogPost:
    post = _own(db, user, post_id)
    if data.get("category_id") != post.category_id:
        _category_usable(db, data.get("category_id"))
    before = _snapshot(post)
    if all(getattr(post, f) == data.get(f) for f in BlogPost.CONTENT):
        db.rollback()
        return post
    for f in BlogPost.CONTENT:
        setattr(post, f, data.get(f))
    if post.status == "PUBLISHED":
        post.status, post.submitted_at = "PENDING_REVIEW", _now()  # re-review; snapshot stays public
    elif post.status == "REJECTED":
        post.status = "DRAFT"
    post.updated_at = func.now()
    audit.stage(db, user, "blog_post.update", target=post, before=before, after=_snapshot)
    _commit(db, "Post was changed at the same time, retry")
    db.refresh(post)
    return post


def submit(db: Session, user: User, post_id: uuid.UUID) -> BlogPost:
    post = _own(db, user, post_id)
    if post.status not in ("DRAFT", "REJECTED"):
        raise _error(db, status.HTTP_409_CONFLICT, f"A {post.status} post cannot be submitted")
    if not (post.body or "").strip():
        raise _error(db, status.HTTP_422_UNPROCESSABLE_ENTITY, "body is required before review")
    _refuse_editor_notes(db, post)
    post.status, post.submitted_at, post.updated_at = "PENDING_REVIEW", _now(), func.now()
    audit.stage(db, user, "blog_post.submit", target=post, after={"status": "PENDING_REVIEW"})
    _commit(db, "Post was changed at the same time, retry")
    db.refresh(post)
    return post


def review(db: Session, user: User, post_id: uuid.UUID, approve: bool, reason: Optional[str]) -> BlogPost:
    post = _get(db, post_id, lock=True)
    if post.status != "PENDING_REVIEW":
        raise _error(db, status.HTTP_409_CONFLICT, "Only a post waiting for review can be reviewed")
    if approve and post.category_id is not None:
        _category_usable(db, post.category_id)
    if approve:
        _refuse_editor_notes(db, post)
    post.reviewed_by, post.reviewed_at, post.updated_at = user.id, _now(), func.now()
    first_publication = approve and post.published is None
    if approve:
        post.status, post.review_note = "PUBLISHED", None
        post.published, post.published_at = audit.snapshot(post, BlogPost.CONTENT), _now()
    else:
        post.status, post.review_note = "REJECTED", reason
    audit.stage(db, user, f"blog_post.{'publish' if approve else 'reject'}", target=post,
                after={"status": post.status, **({"reason": reason} if reason else {})})
    if first_publication:  # Social Mobility SOC-6: followers hear about a new post once
        from app.services.social import notify
        notify.stage_journal_post(db, post.id, post.title, user)
    _commit(db, "Post was changed at the same time, retry")
    db.refresh(post)
    return post


def take_down(db: Session, user: User, post_id: uuid.UUID, reason: str) -> BlogPost:
    post = _get(db, post_id, lock=True)
    if post.published is None:
        raise _error(db, status.HTTP_409_CONFLICT, "Post is not public")
    post.status, post.review_note = "REJECTED", reason
    post.published, post.published_at = None, None
    post.reviewed_by, post.reviewed_at, post.updated_at = user.id, _now(), func.now()
    audit.stage(db, user, "blog_post.take_down", target=post, after={"status": "REJECTED", "reason": reason})
    _commit(db, "Post was changed at the same time, retry")
    db.refresh(post)
    return post


# ---- public ---------------------------------------------------------------------
def _public(db: Session, p: BlogPost, cats: dict, detail: bool = False) -> dict:
    snap = p.published
    cat_id = snap.get("category_id")
    cat = cats.get(uuid.UUID(cat_id)) if cat_id else None
    out = {"id": p.id, "title": snap.get("title") or "", "excerpt": snap.get("excerpt"),
           "category": {"id": cat.id, "name": cat.name, "is_active": cat.is_active} if cat else None,
           "published_at": p.published_at}
    if detail:
        out["body"] = snap.get("body")
    return out


def _cats(db: Session) -> dict:
    return {c.id: c for c in db.query(BlogCategory).all()}


def public_posts(db: Session, *, category_id: Optional[uuid.UUID], q: Optional[str], ids: Optional[list] = None) -> list[dict]:
    query = db.query(BlogPost).filter(BlogPost.published.isnot(None))
    if ids is not None:
        query = query.filter(BlogPost.id.in_(ids))
    if category_id:
        query = query.filter(BlogPost.published["category_id"].astext == str(category_id))
    if q and q.strip():
        needle = q.strip()
        for ch in ("\\", "%", "_"):  # LIKE wildcards are not search syntax here
            needle = needle.replace(ch, "")
        like = f"%{needle}%"
        query = query.filter(or_(BlogPost.published["title"].astext.ilike(like), BlogPost.published["excerpt"].astext.ilike(like)))
    cats = _cats(db)
    return [_public(db, p, cats) for p in query.order_by(BlogPost.published_at.desc()).limit(200).all()]


def public_post(db: Session, post_id: uuid.UUID) -> dict:
    post = db.query(BlogPost).filter(BlogPost.id == post_id, BlogPost.published.isnot(None)).first()
    if post is None:
        raise _error(db, status.HTTP_404_NOT_FOUND, "Post not found")
    return _public(db, post, _cats(db), detail=True)


# ---- bookmarks ------------------------------------------------------------------
def bookmarks(db: Session, user: User) -> list[dict]:
    ids = [b.post_id for b in db.query(BlogBookmark).filter(BlogBookmark.user_id == user.id).all()]
    return public_posts(db, category_id=None, q=None, ids=ids) if ids else []


def bookmark(db: Session, user: User, post_id: uuid.UUID) -> None:
    if db.query(BlogPost.id).filter(BlogPost.id == post_id, BlogPost.published.isnot(None)).first() is None:
        raise _error(db, status.HTTP_404_NOT_FOUND, "Post not found")
    if db.get(BlogBookmark, (user.id, post_id)) is None:
        db.add(BlogBookmark(user_id=user.id, post_id=post_id))
        try:
            db.commit()
        except IntegrityError:  # the same bookmark at the same time: already there
            db.rollback()


def unbookmark(db: Session, user: User, post_id: uuid.UUID) -> None:
    db.query(BlogBookmark).filter(BlogBookmark.user_id == user.id, BlogBookmark.post_id == post_id).delete()
    db.commit()
