"""Stories: create, read the tray, view, delete.

A story lives for 24 hours. Every read filters on `expires_at`, so expiry needs no
job for correctness; a scheduled cleanup only reclaims rows and files later.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, NotFoundError, ValidationError
from app.models import Follow, MediaFile, Story, StoryView, User
from app.models.enums import FollowStatus, MediaKind, UserRole, UserStatus
from app.services import audit
from app.services import media as media_service
from app.services import profiles as profile_service

STORY_TTL = timedelta(hours=24)
MAX_BODY = 500


def now() -> datetime:
    return datetime.now(timezone.utc)


def create_story(
    db: Session, author: User, *, media_id: uuid.UUID | None, body: str | None, background: str | None
) -> Story:
    text = (body or "").strip()
    if media_id is None and not text:
        raise ValidationError("A story needs a photo, a video or some text")
    if len(text) > MAX_BODY:
        raise ValidationError(f"Story text must be {MAX_BODY} characters or fewer")
    if media_id is not None:
        media = db.get(MediaFile, media_id)
        if media is None or media.deleted_at is not None or media.owner_id != author.id:
            raise ValidationError("You can only use your own media")
        if media.kind != MediaKind.ATTACHMENT:
            raise ValidationError("That media cannot be used in a story")
    story = Story(
        author_id=author.id,
        media_id=media_id,
        body=text or None,
        background=background,
        expires_at=now() + STORY_TTL,
    )
    db.add(story)
    db.flush()
    audit.record(db, action="stories.created", actor_id=author.id, target_type="story", target_id=story.id)
    return story


def can_view_story(db: Session, story: Story, viewer: User | None) -> bool:
    """Deny by default: the author sees their own, everyone else follows the profile."""
    if story.deleted_at is not None or story.expires_at <= now():
        return False
    author = db.get(User, story.author_id)
    if author is None or author.status != UserStatus.ACTIVE:
        return False
    if viewer is not None and viewer.id == author.id:
        return True
    if viewer is not None and viewer.role in {UserRole.ADMIN, UserRole.MODERATOR}:
        return True
    if viewer is not None and profile_service.is_blocked_between(db, viewer.id, author.id):
        return False
    return profile_service.can_view_profile(db, author, viewer)


def get_story(db: Session, story_id: uuid.UUID, viewer: User | None) -> Story:
    story = db.get(Story, story_id)
    if story is None or not can_view_story(db, story, viewer):
        raise NotFoundError("Story not found")
    return story


def tray(db: Session, viewer: User) -> list[tuple[User, list[Story], bool]]:
    """Live stories grouped by author: the viewer first, then followed authors.

    Returns `(author, stories, all_seen)` so the UI can ring unseen authors.
    """
    followed = select(Follow.following_id).where(
        Follow.follower_id == viewer.id, Follow.status == FollowStatus.ACCEPTED
    )
    authors = [viewer.id, *list(db.scalars(followed))]
    rows = list(
        db.scalars(
            select(Story)
            .where(Story.expires_at > now(), Story.deleted_at.is_(None), Story.author_id.in_(authors))
            .order_by(Story.created_at.asc())
        )
    )
    seen = set(db.scalars(select(StoryView.story_id).where(StoryView.viewer_id == viewer.id)))
    grouped: dict[uuid.UUID, list[Story]] = {}
    for story in rows:
        if not can_view_story(db, story, viewer):
            continue
        grouped.setdefault(story.author_id, []).append(story)

    ordered: list[tuple[User, list[Story], bool]] = []
    for author_id in [viewer.id, *[a for a in authors if a != viewer.id]]:
        stories = grouped.get(author_id)
        if not stories:
            continue
        author = db.get(User, author_id)
        if author is None:
            continue
        ordered.append((author, stories, all(story.id in seen for story in stories)))
    return ordered


def mark_viewed(db: Session, story: Story, viewer: User) -> None:
    if viewer.id == story.author_id:
        return  # the author's own view is not a view
    existing = db.scalar(
        select(StoryView).where(StoryView.story_id == story.id, StoryView.viewer_id == viewer.id)
    )
    if existing is None:
        db.add(StoryView(story_id=story.id, viewer_id=viewer.id))
        db.flush()


def viewers(db: Session, story: Story, viewer: User) -> tuple[list[User], int]:
    if story.author_id != viewer.id and viewer.role not in {UserRole.ADMIN, UserRole.MODERATOR}:
        raise ForbiddenError("Only the author can see who viewed a story")
    rows = list(
        db.scalars(
            select(StoryView).where(StoryView.story_id == story.id).order_by(StoryView.created_at.desc())
        )
    )
    people: list[User] = []
    for row in rows:
        user = db.get(User, row.viewer_id)
        if user is not None:
            people.append(user)
    return people, len(people)


def delete_story(db: Session, story: Story, viewer: User) -> None:
    if story.author_id != viewer.id and viewer.role not in {UserRole.ADMIN, UserRole.MODERATOR}:
        raise NotFoundError("Story not found")
    story.deleted_at = now()
    db.flush()
    audit.record(db, action="stories.deleted", actor_id=viewer.id, target_type="story", target_id=story.id)


def purge_expired(db: Session) -> int:
    """Reclaim expired stories and their uploads. Correctness never depends on this."""
    rows = list(db.scalars(select(Story).where(Story.expires_at <= now(), Story.deleted_at.is_(None))))
    for story in rows:
        story.deleted_at = now()
        if story.media_id is not None:
            media_service.delete_media(db, db.get(MediaFile, story.media_id))
    db.flush()
    return len(rows)
