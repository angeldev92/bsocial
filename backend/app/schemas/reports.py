"""Report schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import ModerationActionKind, ReportReason, ReportStatus, ReportTarget
from app.schemas.user import UserCard


class ReportCreate(BaseModel):
    target_type: ReportTarget
    target_id: uuid.UUID
    reason: ReportReason
    details: str | None = Field(default=None, max_length=2000)


class ReportOut(BaseModel):
    id: uuid.UUID
    target_type: ReportTarget
    target_id: uuid.UUID
    reason: ReportReason
    details: str | None
    excerpt: str | None
    status: ReportStatus
    created_at: datetime
    reviewed_at: datetime | None
    resolution_note: str | None
    reporter: UserCard | None
    target_state: str
    target_text: str | None


class ReportPage(BaseModel):
    items: list[ReportOut]
    total: int
    limit: int
    offset: int


class ResolveReport(BaseModel):
    action: ModerationActionKind = ModerationActionKind.NONE
    note: str | None = Field(default=None, max_length=2000)


class ModerationSummary(BaseModel):
    by_status: dict[str, int]
    open_total: int
