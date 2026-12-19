"""Shapes for legal documents and acceptances."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class LegalDocumentSummary(BaseModel):
    kind: str
    version: str
    title: str
    requires_acceptance: bool = True


class LegalDocumentOut(BaseModel):
    kind: str
    version: str
    title: str
    body: str
    published_at: datetime
    requires_acceptance: bool


class LegalAcceptIn(BaseModel):
    version: str = Field(min_length=1, max_length=20)


class LegalAcceptanceOut(BaseModel):
    kind: str
    version: str
    accepted_at: datetime


class PendingLegalOut(BaseModel):
    accepted: dict[str, str]
    pending: list[LegalDocumentSummary]
