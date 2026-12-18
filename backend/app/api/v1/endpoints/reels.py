"""Reels: create, stream, one reel, delete, reactions, comments, share."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession, OptionalUser
from app.models.enums import ReactionKind
from app.schemas.common import Message
from app.schemas.content import CommentCreate, CommentOut, CommentPage, ReactionRequest, ReactionSummary
from app.schemas.reels import ReelCreate, ReelOut, ReelPage, ShareOut
from app.services import content as content_service
from app.services import reels as reel_service

router = APIRouter(prefix="/reels", tags=["reels"])


@router.post("", response_model=ReelOut, status_code=status.HTTP_201_CREATED)
def create_reel(payload: ReelCreate, db: DbSession, user: CurrentUser) -> ReelOut:
    reel = reel_service.create_reel(
        db, user, media_id=payload.media_id, caption=payload.caption, visibility=payload.visibility
    )
    return reel_service.serialize(db, user, [reel])[0]


@router.get("", response_model=ReelPage)
def reels_feed(
    db: DbSession,
    user: CurrentUser,
    scope: Annotated[str, Query(pattern="^(following|discover)$")] = "discover",
    tag: str | None = None,
    limit: Annotated[int, Query(ge=1, le=30)] = 10,
    cursor: str | None = None,
) -> ReelPage:
    items, next_cursor = reel_service.feed(db, user, scope=scope, tag=tag, limit=limit, cursor=cursor)
    return ReelPage(
        items=reel_service.serialize(db, user, items),
        next_cursor=next_cursor,
        scope=scope,
        tag=tag,
    )


@router.get("/{reel_id}", response_model=ReelOut)
def get_reel(reel_id: uuid.UUID, db: DbSession, viewer: OptionalUser) -> ReelOut:
    reel = reel_service.get_reel(db, reel_id, viewer)
    return reel_service.serialize(db, viewer, [reel])[0]


@router.delete("/{reel_id}", response_model=Message)
def delete_reel(reel_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Message:
    reel = reel_service.get_reel(db, reel_id, user)
    reel_service.delete_reel(db, user, reel)
    return Message(message="Reel deleted")


@router.put("/{reel_id}/reaction", response_model=ReactionSummary)
def react_to_reel(
    reel_id: uuid.UUID,
    payload: ReactionRequest,
    db: DbSession,
    user: CurrentUser,
) -> ReactionSummary:
    reel = reel_service.get_reel(db, reel_id, user)
    content_service.set_reaction(
        db, user, target_type="content", target_id=reel.content_id, kind=payload.kind, content=reel.content
    )
    summary = content_service.reaction_summary(db, user, target_type="content", target_id=reel.content_id)
    return ReactionSummary(**summary)


@router.delete("/{reel_id}/reaction", response_model=ReactionSummary)
def unreact_to_reel(reel_id: uuid.UUID, db: DbSession, user: CurrentUser) -> ReactionSummary:
    reel = reel_service.get_reel(db, reel_id, user)
    content_service.remove_reaction(db, user, target_type="content", target_id=reel.content_id)
    summary = content_service.reaction_summary(db, user, target_type="content", target_id=reel.content_id)
    return ReactionSummary(**summary)


@router.get("/{reel_id}/comments", response_model=CommentPage)
def list_comments(
    reel_id: uuid.UUID,
    db: DbSession,
    viewer: OptionalUser,
    limit: Annotated[int, Query(ge=1, le=30)] = 20,
    cursor: str | None = None,
) -> CommentPage:
    reel = reel_service.get_reel(db, reel_id, viewer)
    rows, next_cursor = content_service.list_content_comments(db, reel.content, viewer, limit=limit, cursor=cursor)
    return CommentPage(items=content_service.serialize_comments(db, viewer, rows), next_cursor=next_cursor)


@router.post("/{reel_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def create_comment(
    reel_id: uuid.UUID,
    payload: CommentCreate,
    db: DbSession,
    user: CurrentUser,
) -> CommentOut:
    reel = reel_service.get_reel(db, reel_id, user)
    comment = content_service.add_content_comment(
        db, user, reel.content, payload.body, payload.parent_id, target_type="reel", target_id=reel.id
    )
    return content_service.serialize_comments(db, user, [comment])[0]


@router.post("/{reel_id}/share", response_model=ShareOut, status_code=status.HTTP_201_CREATED)
def share_reel(reel_id: uuid.UUID, db: DbSession, user: CurrentUser) -> ShareOut:
    reel = reel_service.get_reel(db, reel_id, user)
    count = reel_service.share_reel(db, reel, user)
    return ShareOut(share_count=count, url=reel_service.share_url(reel))


__all__ = ["router"]
