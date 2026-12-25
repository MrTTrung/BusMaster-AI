"""Blog (SM-F1) request and response models. Plain text only: no HTML is
rendered by the client and no image URL is accepted (storage, Q-04)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

PostStatus = Literal["DRAFT", "PENDING_REVIEW", "PUBLISHED", "REJECTED"]


class CategoryIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=80)
    is_active: bool = True


class CategoryResponse(BaseModel):
    id: UUID
    name: str
    is_active: bool


class PostIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=3, max_length=160)
    excerpt: Optional[str] = Field(None, max_length=300)
    body: Optional[str] = Field(None, max_length=20000)
    category_id: Optional[UUID] = None


class ReasonIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=5, max_length=1000)


class PostContent(BaseModel):
    title: str
    excerpt: Optional[str] = None
    body: Optional[str] = None
    category_id: Optional[UUID] = None


class PostResponse(BaseModel):
    """Author and reviewer view."""

    id: UUID
    author_id: UUID
    author_name: str
    content: PostContent
    status: PostStatus
    published: Optional[PostContent] = None
    published_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    reviewed_at: Optional[datetime] = None
    review_note: Optional[str] = None
    has_unpublished_changes: bool
    updated_at: datetime


class PostOperator(BaseModel):
    name: str
    slug: str
    is_demo: bool = True


class PublicPost(BaseModel):
    """Public allowlist: the published snapshot only, no author identity."""

    id: UUID
    title: str
    excerpt: Optional[str] = None
    category: Optional[CategoryResponse] = None
    published_at: datetime
    operator: Optional[PostOperator] = None  # demo network only


class PublicPostDetail(PublicPost):
    body: Optional[str] = None
