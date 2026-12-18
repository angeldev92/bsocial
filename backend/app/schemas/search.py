"""Search schemas."""

from __future__ import annotations

from pydantic import BaseModel

from app.schemas.content import PostOut
from app.schemas.groups import GroupOut
from app.schemas.pages import PageOut
from app.schemas.reels import ReelOut
from app.schemas.user import UserCard


class SearchTotals(BaseModel):
    people: int
    posts: int
    groups: int
    pages: int
    reels: int


class SearchResults(BaseModel):
    query: str
    people: list[UserCard]
    posts: list[PostOut]
    groups: list[GroupOut]
    pages: list[PageOut]
    reels: list[ReelOut]
    totals: SearchTotals
    limit: int
    offset: int
