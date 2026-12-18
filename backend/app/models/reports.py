"""Reports and the moderation trail.

Anyone may report something; only staff may read the queue or act on it. A report keeps
what the reporter said and what the target was at the time, so a queue entry still makes
sense after the author edits or deletes it. The report itself never grants access to the
target: a moderator reads the target through the same permission rules as everyone else,
and a report about content a moderator cannot see is answered with the target's snapshot
instead of its body.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import ModerationActionKind, ReportReason, ReportStatus, ReportTarget
from app.models.user import enum_column


class Report(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "reports"

    reporter_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    target_type: Mapped[ReportTarget] = mapped_column(
        enum_column(ReportTarget, "report_target"), nullable=False
    )
    target_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    reason: Mapped[ReportReason] = mapped_column(
        enum_column(ReportReason, "report_reason"), nullable=False
    )
    details: Mapped[str | None] = mapped_column(Text)
    # What the reporter saw, kept so the queue survives an edit or a deletion.
    excerpt: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ReportStatus] = mapped_column(
        enum_column(ReportStatus, "report_status"), default=ReportStatus.OPEN, nullable=False
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolution_note: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        # One report per person per target: reporting twice is a no-op, not noise.
        UniqueConstraint("reporter_id", "target_type", "target_id", name="uq_reports_reporter_target"),
        Index("ix_reports_status_created", "status", "created_at"),
        Index("ix_reports_target", "target_type", "target_id"),
    )


class ModerationAction(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Every decision a moderator makes, kept even if the report row changes later."""

    __tablename__ = "moderation_actions"

    moderator_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    report_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("reports.id", ondelete="SET NULL")
    )
    target_type: Mapped[ReportTarget] = mapped_column(
        enum_column(ReportTarget, "report_target"), nullable=False
    )
    target_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    action: Mapped[ModerationActionKind] = mapped_column(
        enum_column(ModerationActionKind, "moderation_action_kind"), nullable=False
    )
    note: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (Index("ix_moderation_actions_target", "target_type", "target_id"),)


__all__ = ["ModerationAction", "Report"]
