"""Conversation and message schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import ConversationKind, MessageRequestStatus
from app.schemas.user import MediaOut, UserCard


class ConversationCreate(BaseModel):
    username: str = Field(min_length=1, max_length=40)


class GroupCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    usernames: list[str] = Field(default_factory=list, max_length=50)


class MessageCreate(BaseModel):
    body: str = Field(default="", max_length=4000)
    media_id: uuid.UUID | None = None
    sticker_id: str | None = Field(default=None, max_length=64)
    reply_to_id: uuid.UUID | None = None


class ReplyPreview(BaseModel):
    """The line a message answers, small enough to sit above a bubble."""

    id: uuid.UUID
    sender_username: str
    excerpt: str


class MessageOut(BaseModel):
    id: uuid.UUID
    sticker_id: str | None = None
    conversation_id: uuid.UUID
    sender: UserCard
    body: str
    media: MediaOut | None = None
    reply_to: ReplyPreview | None = None
    created_at: datetime
    is_mine: bool


class ConversationOut(BaseModel):
    id: uuid.UUID
    kind: ConversationKind
    title: str | None
    participants: list[UserCard]
    last_message: MessageOut | None = None
    unread: int
    request_status: MessageRequestStatus
    requested_by: uuid.UUID | None = None
    last_message_at: datetime | None
    created_at: datetime


class ConversationPage(BaseModel):
    items: list[ConversationOut]
    total: int
    limit: int
    offset: int
    has_more: bool


class MessagePage(BaseModel):
    items: list[MessageOut]
    has_more: bool
