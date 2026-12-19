"""Group schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import ContainerRole, GroupJoinStatus, GroupPrivacy
from app.schemas.user import MediaOut, UserCard


class GroupCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str | None = Field(default=None, min_length=3, max_length=60)
    description: str | None = Field(default=None, max_length=2000)
    rules: str | None = Field(default=None, max_length=5000)
    privacy: GroupPrivacy = GroupPrivacy.PUBLIC


class GroupUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    avatar_id: uuid.UUID | None = None
    cover_id: uuid.UUID | None = None
    description: str | None = Field(default=None, max_length=2000)
    rules: str | None = Field(default=None, max_length=5000)
    privacy: GroupPrivacy | None = None


class GroupOut(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    description: str | None
    rules: str | None
    privacy: GroupPrivacy
    created_at: datetime
    member_count: int
    my_role: ContainerRole | None
    is_member: bool
    can_manage: bool
    avatar: MediaOut | None = None
    cover: MediaOut | None = None


class GroupPage(BaseModel):
    items: list[GroupOut]
    total: int
    limit: int
    offset: int


class JoinRequestCreate(BaseModel):
    message: str | None = Field(default=None, max_length=500)


class JoinResult(BaseModel):
    status: str
    group: GroupOut
    request_id: uuid.UUID | None = None


class JoinRequestOut(BaseModel):
    id: uuid.UUID
    status: GroupJoinStatus
    message: str | None
    created_at: datetime
    user: UserCard


class GroupMemberOut(BaseModel):
    user: UserCard
    role: ContainerRole
    joined_at: datetime


class GroupMemberPage(BaseModel):
    items: list[GroupMemberOut]
    total: int


class RoleUpdate(BaseModel):
    role: ContainerRole


class InviteOut(BaseModel):
    """The token appears here and nowhere else: it is stored only as a hash."""

    id: uuid.UUID
    token: str
    expires_at: datetime


class InviteCard(BaseModel):
    """What an invite link shows: enough to recognise the group, nothing from inside it."""

    name: str
    description: str | None
    privacy: GroupPrivacy
    requires_approval: bool
    is_member: bool
    request_pending: bool
