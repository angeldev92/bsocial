"""Global search across people, posts, groups and reels.

Each section is filtered by the same permission function its own feature uses, so search
can never become a way around a private profile, a private group, a block or a private
reel. Nothing here decides visibility itself.

The term is matched case-insensitively as a substring. `%`, `_` and `\\` in the query are
escaped, so a search for "%" looks for a percent sign instead of matching everything.
"""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.models import Content, Group, Page, Post, Profile, Reel, User
from app.models.enums import UserRole, UserStatus
from app.schemas.content import PostOut
from app.schemas.groups import GroupOut
from app.schemas.pages import PageOut
from app.schemas.reels import ReelOut
from app.schemas.user import UserCard
from app.services import content as content_service
from app.services import groups as group_service
from app.services import pages as page_service
from app.services import permissions
from app.services import profiles as profile_service
from app.services import reels as reel_service

MAX_LIMIT = 30
SECTIONS = ("people", "posts", "groups", "pages", "reels")
SORTS = ("recent", "relevant")


def _like(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _discoverable(person: User, viewer: User | None) -> bool:
    """An account that opted out of discovery is found by itself and by staff only."""
    if person.settings.discoverable:
        return True
    if viewer is None:
        return False
    return viewer.id == person.id or viewer.role == UserRole.ADMIN


def _section(section: str) -> tuple[str, ...]:
    if section == "all":
        return SECTIONS
    if section not in SECTIONS:
        raise ValidationError("Unknown search section")
    return (section,)


def search(
    db: Session,
    viewer: User,
    *,
    q: str,
    section: str = "all",
    sort: str = "recent",
    limit: int = 20,
    offset: int = 0,
) -> dict:
    term = q.strip()
    if not term:
        raise ValidationError("Type something to search for")
    if sort not in SORTS:
        raise ValidationError("Unknown sort order")

    wanted = _section(section)
    limit = max(1, min(limit, MAX_LIMIT))
    offset = max(0, offset)
    pattern = _like(term)
    tag = term.lstrip("#")

    people: list[UserCard] = []
    posts: list[PostOut] = []
    groups: list[GroupOut] = []
    pages: list[PageOut] = []
    reels: list[ReelOut] = []
    totals = {"people": 0, "posts": 0, "groups": 0, "pages": 0, "reels": 0}

    if "people" in wanted:
        rows = list(
            db.scalars(
                select(User)
                .join(Profile, Profile.user_id == User.id)
                .where(
                    User.status == UserStatus.ACTIVE,
                    or_(
                        User.username.ilike(pattern, escape="\\"),
                        Profile.display_name.ilike(pattern, escape="\\"),
                    ),
                )
                .order_by(User.username.asc())
            )
        )
        visible = [
            person
            for person in rows
            if profile_service.can_view_profile(db, person, viewer) and _discoverable(person, viewer)
        ]
        totals["people"] = len(visible)
        people = [profile_service.card_for(db, person, viewer) for person in visible[offset : offset + limit]]

    if "posts" in wanted:
        stmt = (
            select(Post)
            .join(Content, Post.content_id == Content.id)
            .where(Content.deleted_at.is_(None), Post.body.ilike(pattern, escape="\\"))
        )
        if sort == "relevant":
            # A body that starts with the term is a better hit than one that mentions it
            # in passing; recency breaks the tie.
            stmt = stmt.order_by(Post.body.ilike(f"{pattern[1:]}%", escape="\\").desc(), Content.created_at.desc())
        else:
            stmt = stmt.order_by(Content.created_at.desc())
        candidates = list(db.scalars(stmt.limit((offset + limit) * 6)))
        visible_posts = [post for post in candidates if permissions.can_view_content(db, post.content, viewer)]
        totals["posts"] = len(visible_posts)
        posts = content_service.serialize_posts(db, viewer, visible_posts[offset : offset + limit])

    if "groups" in wanted:
        rows = list(
            db.scalars(
                select(Group)
                .where(
                    Group.deleted_at.is_(None),
                    or_(
                        Group.name.ilike(pattern, escape="\\"),
                        Group.description.ilike(pattern, escape="\\"),
                        Group.slug.ilike(pattern, escape="\\"),
                    ),
                )
                .order_by(Group.created_at.desc())
            )
        )
        visible_groups = [group for group in rows if group_service.can_view_group(db, group, viewer)]
        totals["groups"] = len(visible_groups)
        groups = group_service.serialize(db, viewer, visible_groups[offset : offset + limit])

    if "pages" in wanted:
        rows = list(
            db.scalars(
                select(Page)
                .where(
                    Page.deleted_at.is_(None),
                    or_(
                        Page.name.ilike(pattern, escape="\\"),
                        Page.about.ilike(pattern, escape="\\"),
                        Page.slug.ilike(pattern, escape="\\"),
                    ),
                )
                .order_by(Page.created_at.desc())
            )
        )
        totals["pages"] = len(rows)
        pages = page_service.serialize(db, viewer, rows[offset : offset + limit])

    if "reels" in wanted:
        rows = list(
            db.scalars(
                select(Reel)
                .join(Content, Reel.content_id == Content.id)
                .where(
                    Content.deleted_at.is_(None),
                    or_(
                        Reel.caption.ilike(pattern, escape="\\"),
                        Reel.hashtags.like(f"% {tag.lower()} %"),
                    ),
                )
                .order_by(Content.created_at.desc())
            )
        )
        visible_reels = [
            reel
            for reel in rows
            if reel.media_id is not None and permissions.can_view_content(db, reel.content, viewer)
        ]
        totals["reels"] = len(visible_reels)
        reels = reel_service.serialize(db, viewer, visible_reels[offset : offset + limit])

    return {
        "query": term,
        "people": people,
        "posts": posts,
        "groups": groups,
        "pages": pages,
        "reels": reels,
        "totals": totals,
        "limit": limit,
        "offset": offset,
    }
