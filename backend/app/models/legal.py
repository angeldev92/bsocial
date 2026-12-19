"""Legal documents and the record of who accepted which version."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class LegalDocument(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """One version of one document in one language.

    Every version is kept: an acceptance points at the exact text the person
    agreed to, which is the whole point of keeping them.
    """

    __tablename__ = "legal_documents"

    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    language: Mapped[str] = mapped_column(String(5), nullable=False)
    version: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    requires_acceptance: Mapped[bool] = mapped_column(nullable=False, default=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("kind", "language", "version", name="uq_legal_documents_version"),
        Index("ix_legal_documents_kind_language", "kind", "language"),
    )


class LegalAcceptance(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Who accepted which version, and when."""

    __tablename__ = "legal_acceptances"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    version: Mapped[str] = mapped_column(String(20), nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(300))

    __table_args__ = (
        UniqueConstraint("user_id", "kind", "version", name="uq_legal_acceptances_user_version"),
    )
