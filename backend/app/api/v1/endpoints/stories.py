"""Stories: create, tray, view, delete, viewers."""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession, OptionalUser
from app.schemas.common import Message
from app.schemas.stories import (
    StoryCreate,
    StoryOut,
    StoryTray,
    StoryTrayItem,
    StoryViewerOut,
    StoryViewers,
)
from app.schemas.user import MediaOut
from app.services import media as media_service
from app.services import profiles as profile_service
from app.services import stories as story_service

router = APIRouter(prefix="/stories", tags=["stories"])


def _media(db, story) -> MediaOut | None:
    if story.media_id is None:
        return None
    media = media_service.get_media(db, story.media_id) if hasattr(media_service, "get_media") else None
    if media is None:
        from app.models import MediaFile

        media = db.get(MediaFile, story.media_id)
    if media is None or media.deleted_at is not None:
        return None
    return MediaOut(
        id=media.id,
        mime_type=media.mime_type,
        kind=media.kind.value,
        width=media.width,
        height=media.height,
        url=media_service.media_url(media) or "",
        thumbnail_url=f"/api/v1/media/{media.id}?variant=thumb" if media.thumbnail_key else None,
    )


def _out(db, story, viewer, *, seen: bool, view_count: int) -> StoryOut:
    return StoryOut(
        id=story.id,
        body=story.body,
        background=story.background,
        media=_media(db, story),
        created_at=story.created_at,
        expires_at=story.expires_at,
        seen=seen,
        view_count=view_count,
        is_mine=viewer is not None and story.author_id == viewer.id,
    )


@router.post("", response_model=StoryOut, status_code=201)
def create_story(payload: StoryCreate, db: DbSession, user: CurrentUser) -> StoryOut:
    story = story_service.create_story(
        db, user, media_id=payload.media_id, body=payload.body, background=payload.background
    )
    return _out(db, story, user, seen=True, view_count=0)


@router.get("", response_model=StoryTray)
def tray(db: DbSession, user: CurrentUser) -> StoryTray:
    from app.models import StoryView

    items: list[StoryTrayItem] = []
    for author, stories, all_seen in story_service.tray(db, user):
        card = profile_service.card_for(db, author, user)
        items.append(
            StoryTrayItem(
                author=card,
                all_seen=all_seen,
                stories=[
                    _out(
                        db,
                        story,
                        user,
                        seen=db.query(StoryView)
                        .filter(StoryView.story_id == story.id, StoryView.viewer_id == user.id)
                        .first()
                        is not None,
                        view_count=db.query(StoryView).filter(StoryView.story_id == story.id).count(),
                    )
                    for story in stories
                ],
            )
        )
    return StoryTray(items=items)


@router.get("/{story_id}", response_model=StoryOut)
def get_story(story_id: uuid.UUID, db: DbSession, viewer: OptionalUser) -> StoryOut:
    from app.models import StoryView

    story = story_service.get_story(db, story_id, viewer)
    seen = (
        viewer is not None
        and db.query(StoryView).filter(StoryView.story_id == story.id, StoryView.viewer_id == viewer.id).first()
        is not None
    )
    return _out(
        db,
        story,
        viewer,
        seen=bool(seen),
        view_count=db.query(StoryView).filter(StoryView.story_id == story.id).count(),
    )


@router.post("/{story_id}/view", response_model=Message)
def mark_viewed(story_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Message:
    story = story_service.get_story(db, story_id, user)
    story_service.mark_viewed(db, story, user)
    return Message(message="Story viewed")


@router.get("/{story_id}/viewers", response_model=StoryViewers)
def viewers(story_id: uuid.UUID, db: DbSession, user: CurrentUser) -> StoryViewers:
    from app.models import StoryView

    story = story_service.get_story(db, story_id, user)
    people, total = story_service.viewers(db, story, user)
    stamps = {
        row.viewer_id: row.created_at
        for row in db.query(StoryView).filter(StoryView.story_id == story.id).all()
    }
    return StoryViewers(
        total=total,
        items=[
            StoryViewerOut(user=profile_service.card_for(db, person, user), viewed_at=stamps[person.id])
            for person in people
            if person.id in stamps
        ],
    )


@router.delete("/{story_id}", response_model=Message)
def delete_story(story_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Message:
    story = story_service.get_story(db, story_id, user)
    story_service.delete_story(db, story, user)
    return Message(message="Story deleted")


__all__ = ["router"]
