"""Reset the password of an existing user account from the server console.

There is no password-reset API (no user-management contract yet, see
docs/BUSINESS_DECISION_MATRIX.md D-14). This command runs only where the
database credentials already are (backend/.env), adds no endpoint, never
creates an account, and changes nothing but the matched user's
``password_hash`` and ``updated_at``.

Usage (cwd = backend, virtualenv active):

    python -m app.cli.reset_password --email staff1@example.com

The new password is read with a hidden prompt, asked twice. It is never
accepted as an argument, so it does not end up in shell history or process
listings, and it is never printed or logged.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from typing import Optional

from pydantic import BaseModel, EmailStr, ValidationError
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import BCRYPT_MAX_PASSWORD_BYTES, hash_password
from app.core.tenancy import organization_id_for_email, set_organization
from app.models.user import User

MIN_PASSWORD_LENGTH = 8


class PasswordResetError(ValueError):
    """Invalid input or no single matching account; nothing was written."""


class _EmailCheck(BaseModel):
    email: EmailStr


def _validate_password(password: str) -> None:
    if not password or len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordResetError(f"Mật khẩu phải có ít nhất {MIN_PASSWORD_LENGTH} ký tự")
    if len(password.encode("utf-8")) > BCRYPT_MAX_PASSWORD_BYTES:
        raise PasswordResetError(f"Mật khẩu tối đa {BCRYPT_MAX_PASSWORD_BYTES} byte")


def reset_password(db: Session, *, email: str, password: str) -> User:
    try:
        normalized_email = str(_EmailCheck(email=(email or "").strip()).email).lower()
    except ValidationError as exc:
        raise PasswordResetError("Email không hợp lệ") from exc
    _validate_password(password)

    # E-mail is unique across organizations: find the account's organization
    # first, then work inside it (enterprise Q-01; works for the runtime role).
    organization_id = organization_id_for_email(db, normalized_email)
    if organization_id is None:
        raise PasswordResetError("Không tìm thấy tài khoản với email này")
    set_organization(db, organization_id)
    return _reset(db, normalized_email, password)


def _reset(db: Session, normalized_email: str, password: str) -> User:
    try:
        matches = (
            db.query(User)
            .filter(func.lower(User.email) == normalized_email)
            .with_for_update()
            .all()
        )
        if not matches:
            raise PasswordResetError("Không tìm thấy tài khoản với email này")
        if len(matches) > 1:
            raise PasswordResetError("Có nhiều hơn một tài khoản trùng email này; không thay đổi gì")
        user = matches[0]
        user.password_hash = hash_password(password)
        user.updated_at = func.now()
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(user)
    return user


def _read_password() -> str:
    first = getpass.getpass("Mật khẩu mới: ")
    if first != getpass.getpass("Nhập lại mật khẩu mới: "):
        raise PasswordResetError("Hai lần nhập mật khẩu không khớp")
    _validate_password(first)
    return first


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Đặt lại mật khẩu cho một tài khoản AI Smart Bus đã có (chạy trên máy chủ)."
    )
    parser.add_argument("--email", required=True)
    # parse_known_args: argparse would echo unknown arguments back in its error
    # message, which could print a password mistakenly typed on the command line.
    args, unknown = parser.parse_known_args(argv)
    if unknown:
        print(
            "Không đặt lại được mật khẩu: có tham số không hợp lệ (chỉ nhận --email; "
            "mật khẩu luôn được hỏi ẩn, không nhận qua dòng lệnh).",
            file=sys.stderr,
        )
        return 2

    from app.db.session import SessionLocal  # connects using backend/.env

    try:
        password = _read_password()
        with SessionLocal() as db:
            user = reset_password(db, email=args.email, password=password)
            email, role, active = user.email, user.role, user.is_active
    except PasswordResetError as exc:
        print(f"Không đặt lại được mật khẩu: {exc}", file=sys.stderr)
        return 2
    status = "đang hoạt động" if active else "đang bị khóa (is_active=false, không thay đổi)"
    print(f"Đã đặt lại mật khẩu cho {email} (vai trò {role}, {status}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
