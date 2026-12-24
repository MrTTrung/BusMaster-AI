"""Create an organization (company / tenant) from the server console (enterprise Q-01).

There is deliberately no API for this: organizations are provisioned by whoever
runs the server, and no new role was added. Afterwards create its first ADMIN:

    python -m app.cli.create_organization --code nha-xe-a --name "Nhà xe A"
    python -m app.cli.create_user --organization nha-xe-a --email ... --full-name ... --role ADMIN
"""

from __future__ import annotations

import argparse
import re
import sys
from typing import Optional

from sqlalchemy.orm import Session

from app.models.organization import Organization

CODE_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$")


class OrganizationCreationError(ValueError):
    """Invalid input or an existing code; nothing was written."""


DEMO_PREFIX = "demo-"  # SM-K: a demo organization is recognisable by its code and name
DEMO_LABEL = "[DEMO]"


def create_organization(
    db: Session, *, code: str, name: str, is_demo: bool = False, deployment_environment: str = "local"
) -> Organization:
    normalized = (code or "").strip().lower()
    if not CODE_PATTERN.match(normalized):
        raise OrganizationCreationError(
            "Mã tổ chức gồm 3-50 ký tự a-z, 0-9 và dấu gạch ngang, không bắt đầu/kết thúc bằng gạch ngang"
        )
    clean_name = (name or "").strip()
    if is_demo:
        # SM-K-Q3: decided by DEPLOYMENT_ENVIRONMENT, so staging may run APP_ENV=production
        if (deployment_environment or "").strip().lower() not in ("local", "staging"):
            raise OrganizationCreationError("Không tạo tổ chức demo trên môi trường production kinh doanh thật")
        if not normalized.startswith(DEMO_PREFIX):
            raise OrganizationCreationError(f"Mã tổ chức demo phải bắt đầu bằng '{DEMO_PREFIX}'")
        if clean_name and not clean_name.startswith(DEMO_LABEL):
            clean_name = f"{DEMO_LABEL} {clean_name}"
    elif normalized.startswith(DEMO_PREFIX):
        raise OrganizationCreationError(f"Mã bắt đầu bằng '{DEMO_PREFIX}' chỉ dùng cho tổ chức demo (--demo)")
    if not clean_name or len(clean_name) > 255:
        raise OrganizationCreationError("Tên tổ chức không được rỗng và tối đa 255 ký tự")
    if db.query(Organization.id).filter(Organization.code == normalized).first():
        raise OrganizationCreationError("Mã tổ chức đã tồn tại")
    organization = Organization(code=normalized, name=clean_name, is_active=True, is_demo=is_demo)
    db.add(organization)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(organization)
    return organization


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Tạo tổ chức (công ty) AI Smart Bus (chạy trên máy chủ).")
    parser.add_argument("--code", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--demo", action="store_true",
                        help="tổ chức chỉ chứa dữ liệu demo: không thể đặt vé (bị từ chối trên production)")
    args = parser.parse_args(argv)

    from app.core.config import settings
    from app.db.session import SessionLocal  # connects using backend/.env

    try:
        with SessionLocal() as db:
            organization = create_organization(db, code=args.code, name=args.name, is_demo=args.demo,
                                               deployment_environment=settings.deployment_environment)
    except OrganizationCreationError as exc:
        print(f"Không tạo được tổ chức: {exc}", file=sys.stderr)
        return 2
    print(f"Đã tạo tổ chức {organization.code} ({organization.name})"
          + (": tổ chức demo, không thể đặt vé." if organization.is_demo else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
