"""Friend request schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.user import UserCard


class FriendRequestCreate(BaseModel):
    username: str = Field(min_length=1, max_length=40)


class FriendRequestOut(BaseModel):
    id: uuid.UUID
    user: UserCard
    created_at: datetime


class FriendRequestsOut(BaseModel):
    incoming: list[FriendRequestOut]
    outgoing: list[FriendRequestOut]
