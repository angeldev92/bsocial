"""Container-scoped permissions.

Every content decision goes through `can(...)`. The rule is deny by default: an unknown
viewer, an inactive account, a block, or a container the viewer has no role in all
resolve to "no".
"""

from __future__ import annotations

import uuid
from enum import Enum

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError
from app.models import ContainerMember, Content, ContentContainer, Follow, User
from app.models.enums import (
    AudienceVisibility,
    ContainerKind,
    ContainerRole,
    FollowStatus,
    UserRole,
    UserStatus,
)
from app.services import profiles as profile_service


class Capability(str, Enum):
    VIEW = "content.view"
    CREATE = "content.create"
    EDIT = "content.edit"
    DELETE = "content.delete"
    COMMENT = "content.comment"
    MODERATE = "content.moderate"
    MANAGE_CONTAINER = "container.manage"


ROLE_RANK = {
    ContainerRole.MEMBER: 1,
    ContainerRole.MODERATOR: 2,
    ContainerRole.ADMIN: 3,
    ContainerRole.OWNER: 4,
}

CAPABILITY_MIN_ROLE = {
    Capability.VIEW: ContainerRole.MEMBER,
    Capability.CREATE: ContainerRole.MEMBER,
    Capability.COMMENT: ContainerRole.MEMBER,
    Capability.EDIT: ContainerRole.MODERATOR,
    Capability.DELETE: ContainerRole.ADMIN,
    Capability.MODERATE: ContainerRole.MODERATOR,
    Capability.MANAGE_CONTAINER: ContainerRole.OWNER,
}


def user_container(db: Session, user: User) -> ContentContainer:
    """Return (creating if needed) the personal container that owns a user's content."""
    container = db.scalar(
        select(ContentContainer).where(
            ContentContainer.kind == ContainerKind.USER, ContentContainer.owner_id == user.id
        )
    )
    if container is None:
        container = ContentContainer(kind=ContainerKind.USER, owner_id=user.id, display_name=user.username)
        db.add(container)
        db.flush()
        db.add(ContainerMember(container_id=container.id, user_id=user.id, role=ContainerRole.OWNER))
        db.flush()
    return container


def container_role(db: Session, container: ContentContainer, user: User | None) -> ContainerRole | None:
    if user is None:
        return None
    membership = db.scalar(
        select(ContainerMember).where(
            ContainerMember.container_id == container.id, ContainerMember.user_id == user.id
        )
    )
    return membership.role if membership else None


def _is_accepted_follower(db: Session, follower_id: uuid.UUID, author_id: uuid.UUID) -> bool:
    row = db.scalar(select(Follow).where(Follow.follower_id == follower_id, Follow.following_id == author_id))
    return row is not None and row.status == FollowStatus.ACCEPTED


def can_view_content(db: Session, content: Content, viewer: User | None) -> bool:
    """Decide whether a viewer may read one piece of content."""
    if content.deleted_at is not None:
        return False
    # The container comes first: content in a deleted or closed group is gone for
    # everyone, its author included.
    if not _can_view_container_content(db, content, viewer):
        return False
    author = db.get(User, content.author_id)
    if author is None:
        return False
    if viewer is not None and viewer.id == author.id:
        return True
    if viewer is not None and viewer.role in {UserRole.ADMIN, UserRole.MODERATOR}:
        return True
    if author.status != UserStatus.ACTIVE:
        return False
    if viewer is not None and profile_service.is_blocked_between(db, viewer.id, author.id):
        return False

    # The author's profile gates their content: a private account's posts are not
    # public just because the post itself was marked public.
    profile_visible = profile_service.can_view_profile(db, author, viewer)

    if content.visibility == AudienceVisibility.PRIVATE:
        return False  # the author was handled above
    if content.visibility == AudienceVisibility.FOLLOWERS:
        return viewer is not None and _is_accepted_follower(db, viewer.id, author.id)
    return profile_visible


def _can_view_container_content(db: Session, content: Content, viewer: User | None) -> bool:
    """A private group's content is readable by its members only."""
    from app.models import Group, Page
    from app.models.enums import GroupPrivacy

    container = db.get(ContentContainer, content.container_id)
    if container is None:
        return True
    if container.kind == ContainerKind.PAGE:
        # Pages are public, but a deleted page has no audience at all.
        page = db.scalar(select(Page).where(Page.container_id == container.id))
        return page is not None and page.deleted_at is None
    if container.kind != ContainerKind.GROUP:
        return True
    group = db.scalar(select(Group).where(Group.container_id == container.id))
    if group is None or group.deleted_at is not None:
        return False  # a container whose group is gone has no audience
    if group.privacy == GroupPrivacy.PUBLIC:
        return True
    return viewer is not None and container_role(db, container, viewer) is not None


def can(
    db: Session,
    user: User | None,
    capability: Capability,
    *,
    content: Content | None = None,
    container: ContentContainer | None = None,
) -> bool:
    if user is None or user.status != UserStatus.ACTIVE:
        return False
    if user.role in {UserRole.ADMIN, UserRole.MODERATOR} and capability in {
        Capability.VIEW,
        Capability.EDIT,
        Capability.DELETE,
        Capability.MODERATE,
    }:
        return True

    if content is not None:
        if capability in {Capability.VIEW, Capability.COMMENT}:
            return can_view_content(db, content, user)
        if content.author_id == user.id and capability in {Capability.EDIT, Capability.DELETE}:
            return True
        container = container or db.get(ContentContainer, content.container_id)

    if container is None:
        return False

    role = container_role(db, container, user)
    if role is None:
        return False
    required = CAPABILITY_MIN_ROLE.get(capability)
    if required is None:
        return False
    return ROLE_RANK[role] >= ROLE_RANK[required]


def require(
    db: Session,
    user: User | None,
    capability: Capability,
    *,
    content: Content | None = None,
    container: ContentContainer | None = None,
) -> None:
    if not can(db, user, capability, content=content, container=container):
        raise ForbiddenError("You are not allowed to do that")
