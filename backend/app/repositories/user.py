from typing import Optional
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    def get(self, db: Session, user_id: UUID) -> Optional[User]:
        return db.get(User, user_id)

    def get_by_email(self, db: Session, email: str) -> Optional[User]:
        normalized = email.strip().lower()
        return (
            db.query(User)
            .filter(func.lower(User.email) == normalized)
            .first()
        )


user_repo = UserRepository()
