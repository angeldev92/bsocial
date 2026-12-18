"""Reels: short vertical videos that live in their own stream.

A reel is a `Content` row of type `reel` plus one video. Everything that is not
specific to video (visibility, likes, comments, moderation) reuses the shared
content envelope, so a reel cannot drift from a post's permission rules.
"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Index, Integer, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.content import Content


class Reel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """One short video. `media_id` is nullable only so a purged upload cannot orphan the row."""

    __tablename__ = "reels"

    content_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("content.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    media_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("media_files.id", ondelete="SET NULL")
    )
    caption: Mapped[str | None] = mapped_column(Text)
    # Space-padded, lowercased tags (" food travel ") so a tag filter is an exact
    # whole-word match instead of a prefix of a longer tag.
    hashtags: Mapped[str | None] = mapped_column(String(500))
    share_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)

    content: Mapped[Content] = relationship()

    __table_args__ = (Index("ix_reels_media", "media_id"),)
