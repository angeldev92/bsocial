"""Groups: create, discover, join, moderate, members and group posts."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession, OptionalUser
from app.models import User
from app.models.enums import ContainerRole
from app.schemas.common import Message
from app.schemas.content import FeedPage, PostCreate
from app.schemas.groups import (
    GroupCreate,
    GroupMemberOut,
    GroupMemberPage,
    GroupOut,
    GroupPage,
    GroupUpdate,
    JoinRequestCreate,
    JoinRequestOut,
    JoinResult,
    RoleUpdate,
)
from app.services import content as content_service
from app.services import groups as group_service
from app.services import profiles as profile_service

router = APIRouter(prefix="/groups", tags=["groups"])


def _out(db, group, viewer, *, member_count: int | None = None) -> GroupOut:
    role = group_service.role_of(db, group, viewer)
    return GroupOut(
        id=group.id,
        slug=group.slug,
        name=group.name,
        description=group.description,
        rules=group.rules,
        privacy=group.privacy,
        created_at=group.created_at,
        member_count=member_count if member_count is not None else group_service.member_count(db, group),
        my_role=role,
        is_member=role is not None,
        can_manage=role in {ContainerRole.OWNER, ContainerRole.ADMIN},
    )


@router.post("", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
def create_group(payload: GroupCreate, db: DbSession, user: CurrentUser) -> GroupOut:
    group = group_service.create_group(
        db,
        user,
        name=payload.name,
        slug=payload.slug,
        description=payload.description,
        privacy=payload.privacy,
        rules=payload.rules,
    )
    return _out(db, group, user, member_count=1)


@router.get("", response_model=GroupPage)
def list_groups(
    db: DbSession,
    viewer: OptionalUser,
    q: str | None = None,
    limit: Annotated[int, Query(ge=1, le=30)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> GroupPage:
    rows, total = group_service.discover(db, viewer, q=q, limit=limit, offset=offset)
    return GroupPage(items=[_out(db, group, viewer) for group in rows], total=total, limit=limit, offset=offset)


@router.get("/{group_id}", response_model=GroupOut)
def get_group(group_id: uuid.UUID, db: DbSession, viewer: OptionalUser) -> GroupOut:
    return _out(db, group_service.get_group(db, group_id, viewer), viewer)


@router.get("/by-slug/{slug}", response_model=GroupOut)
def get_group_by_slug(slug: str, db: DbSession, viewer: OptionalUser) -> GroupOut:
    return _out(db, group_service.by_slug(db, slug, viewer), viewer)


@router.patch("/{group_id}", response_model=GroupOut)
def update_group(group_id: uuid.UUID, payload: GroupUpdate, db: DbSession, user: CurrentUser) -> GroupOut:
    group = group_service.get_group(db, group_id, user)
    updated = group_service.update_group(db, user, group, payload.model_dump(exclude_unset=True))
    return _out(db, updated, user)


@router.delete("/{group_id}", response_model=Message)
def delete_group(group_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Message:
    group = group_service.get_group(db, group_id, user)
    group_service.delete_group(db, user, group)
    return Message(message="Group deleted")


@router.post("/{group_id}/join", response_model=JoinResult, status_code=status.HTTP_201_CREATED)
def join_group(
    group_id: uuid.UUID, payload: JoinRequestCreate, db: DbSession, user: CurrentUser
) -> JoinResult:
    group = group_service.join_target(db, group_id)
    outcome, request = group_service.join(db, group, user, payload.message)
    db.refresh(group)
    return JoinResult(status=outcome, group=_out(db, group, user), request_id=request.id if request else None)


@router.delete("/{group_id}/join", response_model=Message)
def leave_group(group_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Message:
    group = group_service.get_group(db, group_id, user)
    group_service.leave(db, group, user)
    return Message(message="You left the group")


@router.get("/{group_id}/requests", response_model=list[JoinRequestOut])
def join_requests(group_id: uuid.UUID, db: DbSession, user: CurrentUser) -> list[JoinRequestOut]:
    group = group_service.get_group(db, group_id, user)
    rows = group_service.pending_requests(db, group, user)
    out: list[JoinRequestOut] = []
    for request in rows:
        person = db.get(User, request.user_id)
        if person is None:
            continue
        out.append(
            JoinRequestOut(
                id=request.id,
                status=request.status,
                message=request.message,
                created_at=request.created_at,
                user=profile_service.card_for(db, person, user),
            )
        )
    return out


@router.post("/{group_id}/requests/{request_id}/approve", response_model=Message)
def approve_request(group_id: uuid.UUID, request_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Message:
    group = group_service.get_group(db, group_id, user)
    group_service.decide_request(db, group, user, request_id, approve=True)
    return Message(message="Request approved")


@router.post("/{group_id}/requests/{request_id}/decline", response_model=Message)
def decline_request(group_id: uuid.UUID, request_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Message:
    group = group_service.get_group(db, group_id, user)
    group_service.decide_request(db, group, user, request_id, approve=False)
    return Message(message="Request declined")


@router.get("/{group_id}/members", response_model=GroupMemberPage)
def members(group_id: uuid.UUID, db: DbSession, viewer: OptionalUser) -> GroupMemberPage:
    group = group_service.get_group(db, group_id, viewer)
    rows = group_service.members(db, group, viewer)
    return GroupMemberPage(
        total=len(rows),
        items=[
            GroupMemberOut(user=profile_service.card_for(db, person, viewer), role=role, joined_at=group.created_at)
            for person, role in rows
        ],
    )


@router.patch("/{group_id}/members/{member_id}", response_model=Message)
def set_role(
    group_id: uuid.UUID, member_id: uuid.UUID, payload: RoleUpdate, db: DbSession, user: CurrentUser
) -> Message:
    group = group_service.get_group(db, group_id, user)
    group_service.set_role(db, group, user, member_id, payload.role)
    return Message(message="Role updated")


@router.delete("/{group_id}/members/{member_id}", response_model=Message)
def remove_member(group_id: uuid.UUID, member_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Message:
    group = group_service.get_group(db, group_id, user)
    group_service.kick(db, group, user, member_id)
    return Message(message="Member removed")


@router.get("/{group_id}/posts", response_model=FeedPage)
def group_posts(group_id: uuid.UUID, db: DbSession, viewer: OptionalUser) -> FeedPage:
    group = group_service.get_group(db, group_id, viewer)
    posts = group_service.group_posts(db, group, viewer)
    return FeedPage(items=content_service.serialize_posts(db, viewer, posts), next_cursor=None, scope="group")


@router.post("/{group_id}/posts", response_model=FeedPage, status_code=status.HTTP_201_CREATED)
def create_group_post(
    group_id: uuid.UUID, payload: PostCreate, db: DbSession, user: CurrentUser
) -> FeedPage:
    group = group_service.get_group(db, group_id, user)
    post = group_service.create_group_post(db, user, group, payload)
    return FeedPage(items=content_service.serialize_posts(db, user, [post]), next_cursor=None, scope="group")


__all__ = ["router"]
