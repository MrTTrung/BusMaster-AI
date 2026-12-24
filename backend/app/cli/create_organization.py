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


def create_organization(db: Session, *, code: str, name: str) -> Organization:
    normalized = (code or "").strip().lower()
    if not CODE_PATTERN.match(normalized):
        raise OrganizationCreationError(
            "Mã tổ chức gồm 3-50 ký tự a-z, 0-9 và dấu gạch ngang, không bắt đầu/kết thúc bằng gạch ngang"
        )
    clean_name = (name or "").strip()
    if not clean_name or len(clean_name) > 255:
        raise OrganizationCreationError("Tên tổ chức không được rỗng và tối đa 255 ký tự")
    if db.query(Organization.id).filter(Organization.code == normalized).first():
        raise OrganizationCreationError("Mã tổ chức đã tồn tại")
    organization = Organization(code=normalized, name=clean_name, is_active=True)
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
    args = parser.parse_args(argv)

    from app.db.session import SessionLocal  # connects using backend/.env

    try:
        with SessionLocal() as db:
            organization = create_organization(db, code=args.code, name=args.name)
    except OrganizationCreationError as exc:
        print(f"Không tạo được tổ chức: {exc}", file=sys.stderr)
        return 2
    print(f"Đã tạo tổ chức {organization.code} ({organization.name}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
