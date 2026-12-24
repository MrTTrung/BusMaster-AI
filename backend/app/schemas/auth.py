from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    # Reject unknown fields so a client cannot smuggle a role or permission
    # claim into the login request.
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: EmailStr
    phone: Optional[str] = None
    role: str
    is_active: bool
    branch_id: Optional[UUID] = None  # SM-A2: assigned branch of a STAFF account
    organization_is_demo: bool = False  # SM-K: the client shows the DEMO banner (set by /me and login)
    created_at: datetime
    updated_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse
