"""Shapes for signing in with an outside provider."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class FacebookStartOut(BaseModel):
    authorize_url: str
    state: str


class FacebookCallbackIn(BaseModel):
    code: str = Field(min_length=1, max_length=2000)
    state: str = Field(min_length=1, max_length=200)


class LinkedAccountOut(BaseModel):
    provider: str
    email: str | None = None
    linked_at: datetime


class DataDeletionIn(BaseModel):
    signed_request: str = Field(min_length=1)


class DataDeletionOut(BaseModel):
    url: str
    confirmation_code: str
