"""Groups: a container with members, roles, rules and a privacy setting.

A group is not a new kind of content: it is a `ContentContainer` of kind GROUP, which is
what already carries members, roles and the capability checks. The group row only adds
the things a group has that a profile does not (a slug, a privacy setting, rules) plus
the join requests a private group needs.

The table is `social_groups` because `groups` is a keyword in PostgreSQL.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.content import ContentContainer
from app.models.enums import GroupJoinStatus, GroupPrivacy
from app.models.user import enum_column


class Group(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "social_groups"

    container_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("content_containers.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    slug: Mapped[str] = mapped_column(String(60), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    privacy: Mapped[GroupPrivacy] = mapped_column(
        enum_column(GroupPrivacy, "group_privacy"), default=GroupPrivacy.PUBLIC, nullable=False
    )
    rules: Mapped[str | None] = mapped_column(Text)
    avatar_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("media_files.id", ondelete="SET NULL")
    )
    cover_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("media_files.id", ondelete="SET NULL")
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    container: Mapped[ContentContainer] = relationship()

    __table_args__ = (Index("ix_social_groups_privacy", "privacy"),)


class GroupInvite(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """A link a manager hands out. Only the hash of the token is stored.

    The raw token exists once, in the response that created it: a leaked database dump
    cannot be replayed as invite links, and nothing about the token reaches the logs.
    """

    __tablename__ = "group_invites"

    group_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("social_groups.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (Index("ix_group_invites_group", "group_id"),)


class GroupJoinRequest(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """One request per person per group; asking again after a decline updates it."""

    __tablename__ = "group_join_requests"

    group_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("social_groups.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[GroupJoinStatus] = mapped_column(
        enum_column(GroupJoinStatus, "group_join_status"), default=GroupJoinStatus.PENDING, nullable=False
    )
    message: Mapped[str | None] = mapped_column(String(500))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (
        UniqueConstraint("group_id", "user_id", name="uq_group_join_requests_group_user"),
        Index("ix_group_join_requests_group_status", "group_id", "status"),
    )
