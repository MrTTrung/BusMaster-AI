"""Seed the BusMaster Journal of one organization (SM-K).

    python -m app.cli.seed_journal --as admin@example.com [--organization default] [--dry-run] [--categories-only]

Run on the server, like the other CLIs (it connects using backend/.env).

- Creates the missing categories of ``journal_content.CATEGORIES``. A category
  that already exists, active or not, is left as the administrator set it.
- Creates the editorial articles of ``journal_content.ARTICLES`` as DRAFTs
  written by the ``--as`` account. Nothing is submitted, approved or published.
- Idempotent: an article is skipped when its seed key is in the audit trail
  (so a renamed draft is not recreated) or when a post with the same title
  exists. Existing rows are never changed.
- Goes through the blog service, so validation and the audit trail apply.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.cli import journal_content as content
from app.core.tenancy import organization_id_for_code, organization_id_for_email, set_organization
from app.models.audit_log import AuditLog
from app.models.blog import BlogCategory, BlogPost
from app.models.organization import Organization
from app.models.user import User
from app.services import blog, demo

SEED_ACTION = "blog_post.create"


class SeedError(ValueError):
    """Invalid input; nothing was written."""


@dataclass
class Report:
    created: list[str] = field(default_factory=list)
    existing: list[str] = field(default_factory=list)
    inactive: list[str] = field(default_factory=list)


def resolve_actor(db: Session, email: str, organization_code: Optional[str], roles: tuple[str, ...]) -> User:
    """The active account acting for the seed, bound to its organization."""
    email = (email or "").strip().lower()
    organization_id = organization_id_for_email(db, email)
    if organization_id is None:
        raise SeedError("Không có tài khoản với email này")
    if organization_code:
        expected = organization_id_for_code(db, organization_code.strip())
        if expected is None:
            raise SeedError("Không có tổ chức đang hoạt động với mã này")
        if expected != organization_id:
            raise SeedError("Tài khoản không thuộc tổ chức đã chọn")
    set_organization(db, organization_id)
    try:
        demo.refuse_on_production(db.get(Organization, organization_id))  # SM-K-Q3
    except HTTPException as exc:
        raise SeedError("Tổ chức demo không được dùng trên môi trường production") from exc
    user = db.query(User).filter(func.lower(User.email) == email).first()
    if user is None or not user.is_active:
        raise SeedError("Tài khoản không hoạt động")
    if user.role not in roles:
        raise SeedError(f"Tài khoản phải có vai trò: {', '.join(roles)}")
    return user


def seed_categories(db: Session, admin: User, *, dry_run: bool = False) -> Report:
    report = Report()
    existing = {c.name.strip().lower(): c for c in db.query(BlogCategory).all()}
    for name in content.CATEGORIES:
        found = existing.get(name.lower())
        if found is not None:
            (report.existing if found.is_active else report.inactive).append(name)
            continue
        if not dry_run:
            blog.save_category(db, admin, {"name": name, "is_active": True})
        report.created.append(name)
    return report


def _seeded_keys(db: Session) -> set[str]:
    rows = db.query(AuditLog.changes["seed_key"].astext).filter(
        AuditLog.action == SEED_ACTION, AuditLog.changes["seed_key"].astext.isnot(None)
    ).all()
    return {key for (key,) in rows}


def seed_drafts(db: Session, author: User, *, dry_run: bool = False) -> Report:
    report = Report()
    categories = {c.name.strip().lower(): c for c in db.query(BlogCategory).all()}
    titles = {t.strip().lower() for (t,) in db.query(BlogPost.title).all()}
    keys = _seeded_keys(db)
    for article in content.ARTICLES:
        if article["key"] in keys or article["title"].lower() in titles:
            report.existing.append(article["key"])
            continue
        category = categories.get(article["category"].lower())
        if category is None or not category.is_active:
            if dry_run and category is None:  # would be created by the category step
                report.created.append(article["key"])
                continue
            raise SeedError(f"Danh mục chưa có hoặc đã tắt: {article['category']}")
        if not dry_run:
            blog.create(
                db,
                author,
                {"title": article["title"], "excerpt": article["excerpt"], "body": article["body"],
                 "category_id": category.id},
                audit_extra={"seed_key": article["key"]},
            )
        report.created.append(article["key"])
    return report


def _print(label: str, report: Report) -> None:
    print(f"{label}: tạo mới {len(report.created)}, đã có {len(report.existing)}"
          + (f", đang tắt {len(report.inactive)}" if report.inactive else ""))
    for item in report.created:
        print(f"  + {item}")
    for item in report.inactive:
        print(f"  ! {item} (đang tắt, giữ nguyên)")


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Khởi tạo danh mục và bài nháp BusMaster Journal.")
    parser.add_argument("--as", dest="actor", required=True, help="email tài khoản ADMIN thực hiện")
    parser.add_argument("--organization", help="mã tổ chức (kiểm tra tài khoản thuộc tổ chức này)")
    parser.add_argument("--dry-run", action="store_true", help="chỉ báo cáo, không ghi gì")
    parser.add_argument("--categories-only", action="store_true", help="chỉ tạo danh mục")
    args = parser.parse_args(argv)

    from app.core.config import settings
    from app.db.session import SessionLocal, engine  # connects using backend/.env
    from app.services import audit

    try:
        if not args.dry_run:
            audit.configure_audit(engine, settings.APP_ENV)
            if not audit.is_enabled():
                raise SeedError("Bảng audit_logs chưa có: hãy chạy migration trước")
        with SessionLocal() as db:
            admin = resolve_actor(db, args.actor, args.organization, ("ADMIN",))
            _print("Danh mục", seed_categories(db, admin, dry_run=args.dry_run))
            if not args.categories_only:
                _print("Bài nháp", seed_drafts(db, admin, dry_run=args.dry_run))
            if args.dry_run:
                db.rollback()
                print("Chạy thử: không ghi dữ liệu.")
    except SeedError as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 2
    print("Bài nháp cần được biên tập (xóa các ghi chú [[BIÊN TẬP: ...]]) rồi gửi duyệt như bài thường.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
