"""Admin dashboard schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import UserRole, UserStatus


class AdminUserOut(BaseModel):
    id: uuid.UUID
    username: str
    email: str
    display_name: str
    role: UserRole
    status: UserStatus
    email_verified: bool
    created_at: datetime
    last_login_at: datetime | None = None
    suspended_until: datetime | None = None
    moderation_reason: str | None = None


class AdminStats(BaseModel):
    total_users: int
    active_users_30d: int
    new_users_7d: int
    verified_users: int
    suspended_users: int
    pending_reports: int = 0
    media_storage_bytes: int


class SuspendRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=255)
    days: int | None = Field(default=None, ge=1, le=365)


class BanRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=255)


class AuditLogOut(BaseModel):
    id: uuid.UUID
    actor_id: uuid.UUID | None
    action: str
    target_type: str | None
    target_id: str | None
    metadata: dict | None = None
    ip_address: str | None
    created_at: datetime
