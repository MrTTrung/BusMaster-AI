"""Create a user account from the server console.

There is no user-management API yet (docs/BUSINESS_DECISION_MATRIX.md D-14:
ADMIN provisions accounts; the user CRUD contract is still open). A fresh
installation therefore needs a way to create its first ADMIN. This command
runs only where the database credentials already are (backend/.env), adds no
endpoint, and writes nothing but the one users row.

Usage (cwd = backend, virtualenv active):

    python -m app.cli.create_user --email admin@example.com --full-name "Quản trị" --role ADMIN

The account belongs to one organization (enterprise Q-01): --organization takes
its code (default: "default"; create others with app.cli.create_organization).

The password is read with a hidden prompt (asked twice), or from standard input
with --password-stdin for automation. It is never accepted as an argument, so
it does not end up in shell history or process listings, and it is never
printed.
"""

from __future__ import annotations

import argparse
import getpass
import sys
import uuid
from typing import Optional

from pydantic import BaseModel, EmailStr, ValidationError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.core.tenancy import organization_id_for_code, set_organization, system_scope
from app.models.user import User
from app.repositories.user import user_repo

ROLES = ("ADMIN", "STAFF", "DRIVER", "CUSTOMER")
MIN_PASSWORD_LENGTH = 8


class UserCreationError(ValueError):
    """Invalid input or an existing account; nothing was written."""


class _EmailCheck(BaseModel):
    email: EmailStr


def create_user(
    db: Session,
    *,
    email: str,
    full_name: str,
    role: str,
    password: str,
    phone: Optional[str] = None,
    organization_code: str = "default",
) -> User:
    try:
        normalized_email = str(_EmailCheck(email=email.strip()).email).lower()
    except ValidationError as exc:
        raise UserCreationError("Email không hợp lệ") from exc
    name = (full_name or "").strip()
    if not name or len(name) > 255:
        raise UserCreationError("Họ tên không được rỗng và tối đa 255 ký tự")
    normalized_role = (role or "").strip().upper()
    if normalized_role not in ROLES:
        raise UserCreationError(f"Vai trò phải là một trong: {', '.join(ROLES)}")
    if not password or len(password) < MIN_PASSWORD_LENGTH:
        raise UserCreationError(f"Mật khẩu phải có ít nhất {MIN_PASSWORD_LENGTH} ký tự")
    clean_phone = (phone or "").strip() or None
    if clean_phone and len(clean_phone) > 50:
        raise UserCreationError("Số điện thoại tối đa 50 ký tự")
    organization_id = organization_id_for_code(db, (organization_code or "").strip())
    if organization_id is None:
        raise UserCreationError("Không có tổ chức đang hoạt động với mã này")
    with system_scope(db):  # e-mail is unique across organizations
        if user_repo.get_by_email(db, normalized_email):
            raise UserCreationError("Email đã được dùng cho một tài khoản khác")
    set_organization(db, organization_id)

    user = User(
        id=uuid.uuid4(),
        full_name=name,
        email=normalized_email,
        phone=clean_phone,
        password_hash=hash_password(password),
        role=normalized_role,
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(user)
    return user


def _read_password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    first = getpass.getpass("Mật khẩu: ")
    if first != getpass.getpass("Nhập lại mật khẩu: "):
        raise UserCreationError("Hai lần nhập mật khẩu không khớp")
    return first


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Tạo tài khoản AI Smart Bus (chạy trên máy chủ).")
    parser.add_argument("--email", required=True)
    parser.add_argument("--full-name", required=True)
    parser.add_argument("--role", required=True, choices=[r.lower() for r in ROLES] + list(ROLES))
    parser.add_argument("--phone")
    parser.add_argument("--organization", default="default", help="mã tổ chức (mặc định: default)")
    parser.add_argument("--password-stdin", action="store_true", help="đọc mật khẩu từ một dòng stdin")
    args = parser.parse_args(argv)

    from app.db.session import SessionLocal  # connects using backend/.env

    try:
        password = _read_password(args.password_stdin)
        with SessionLocal() as db:
            user = create_user(
                db,
                email=args.email,
                full_name=args.full_name,
                role=args.role,
                password=password,
                phone=args.phone,
                organization_code=args.organization,
            )
    except UserCreationError as exc:
        print(f"Không tạo được tài khoản: {exc}", file=sys.stderr)
        return 2
    print(f"Đã tạo tài khoản {user.email} (vai trò {user.role}, id {user.id}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
