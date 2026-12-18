"""Global search: people, posts, groups and reels in one call."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.schemas.search import SearchResults, SearchTotals
from app.services import search as search_service

router = APIRouter(prefix="/search", tags=["search"])

Section = Literal["all", "people", "posts", "groups", "reels"]
Sort = Literal["recent", "relevant"]


@router.get("", response_model=SearchResults)
def search(
    db: DbSession,
    user: CurrentUser,
    q: Annotated[str, Query(min_length=1, max_length=100)],
    type: Section = "all",
    sort: Sort = "recent",
    limit: Annotated[int, Query(ge=1, le=30)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SearchResults:
    result = search_service.search(db, user, q=q, section=type, sort=sort, limit=limit, offset=offset)
    result["totals"] = SearchTotals(**result["totals"])
    return SearchResults(**result)


__all__ = ["router"]
