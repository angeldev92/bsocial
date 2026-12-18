"""Notification schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.enums import NotificationType
from app.schemas.user import UserCard


class NotificationOut(BaseModel):
    id: uuid.UUID
    type: NotificationType
    actor: UserCard | None = None
    target_type: str | None = None
    target_id: uuid.UUID | None = None
    payload: dict | None = None
    read_at: datetime | None = None
    created_at: datetime


class NotificationPage(BaseModel):
    items: list[NotificationOut]
    total: int
    unread: int
    limit: int
    offset: int
    has_more: bool


class UnreadCount(BaseModel):
    unread: int


class PreferenceOut(BaseModel):
    type: NotificationType
    in_app: bool
    email: bool


class PreferenceUpdate(BaseModel):
    in_app: bool | None = None
    email: bool | None = None
