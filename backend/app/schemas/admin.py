"""Admin dashboard schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import ModerationActionKind, ReportTarget, UserRole, UserStatus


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


class Overview(BaseModel):
    """Everything the dashboard's front page shows, in one request."""

    total_users: int
    active_users_30d: int
    active_users_24h: int
    new_users_24h: int
    new_users_7d: int
    verified_users: int
    suspended_users: int
    banned_users: int
    total_posts: int
    total_comments: int
    total_groups: int
    total_pages: int
    total_messages: int
    total_reels: int
    total_stories: int
    reports_open: int
    reports_total: int
    media_storage_bytes: int
    media_files: int


class AnalyticsPoint(BaseModel):
    day: str
    users: int
    posts: int
    comments: int
    messages: int


class Analytics(BaseModel):
    days: int
    points: list[AnalyticsPoint]


class ModerationActionOut(BaseModel):
    id: uuid.UUID
    moderator_id: uuid.UUID | None
    moderator_username: str | None
    report_id: uuid.UUID | None
    target_type: ReportTarget
    target_id: uuid.UUID
    action: ModerationActionKind
    note: str | None
    created_at: datetime


class SettingOut(BaseModel):
    key: str
    kind: str
    label: str
    help: str
    value: Any
    min: int | None = None
    max: int | None = None


class SettingsOut(BaseModel):
    items: list[SettingOut]


class SettingsUpdate(BaseModel):
    values: dict[str, Any] = Field(min_length=1)


class HealthOut(BaseModel):
    status: str
    database: str
    version: str
    uptime_seconds: int
    environment: str
    migrations: str


class JobsOut(BaseModel):
    email_pending: int
    email_sent: int
    email_failed: int
    recent: list[dict]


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
