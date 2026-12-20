"""Page schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import ContainerRole, PageCategory, PagePrivacy
from app.schemas.user import MediaOut, UserCard


class PageCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str | None = Field(default=None, min_length=3, max_length=60)
    category: PageCategory = PageCategory.BUSINESS
    about: str | None = Field(default=None, max_length=2000)
    website: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=120)
    accent: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")


class PageUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    avatar_id: uuid.UUID | None = None
    cover_id: uuid.UUID | None = None
    category: PageCategory | None = None
    about: str | None = Field(default=None, max_length=2000)
    website: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=120)
    accent: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    # Who may read what the page publishes. The page stays findable either way.
    privacy: PagePrivacy | None = None


class PageOut(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    category: PageCategory
    about: str | None
    website: str | None
    location: str | None
    accent: str
    privacy: PagePrivacy
    created_at: datetime
    follower_count: int
    post_count: int
    my_role: ContainerRole | None
    is_following: bool
    can_manage: bool
    can_post: bool
    avatar: MediaOut | None = None
    cover: MediaOut | None = None


class PageMemberOut(BaseModel):
    user: UserCard
    role: ContainerRole


class PageMemberPage(BaseModel):
    items: list[PageMemberOut]
    total: int


class PageRoleUpdate(BaseModel):
    role: ContainerRole


class PageAnalytics(BaseModel):
    followers: int
    new_followers_7d: int
    posts: int
    reactions: int
    comments: int
    top_posts: list[dict]
