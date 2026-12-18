"""Friend requests, the friend list and unfriending."""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession, OptionalUser, PaginationParams
from app.core.errors import NotFoundError
from app.models import User
from app.models.enums import UserRole, UserStatus
from app.schemas.common import Message, Page
from app.schemas.friends import FriendRequestCreate, FriendRequestOut, FriendRequestsOut
from app.schemas.user import UserCard
from app.services import auth as auth_service
from app.services import friends as friend_service
from app.services import profiles as profile_service

router = APIRouter(prefix="/friends", tags=["friends"])


def _target(username: str, db: DbSession, viewer: User | None) -> User:
    target = auth_service.get_user_by_username(db, username)
    if target is None:
        raise NotFoundError("Account not found")
    if target.status != UserStatus.ACTIVE and not (viewer is not None and viewer.role == UserRole.ADMIN):
        raise NotFoundError("Account not found")
    return target


@router.get("", response_model=Page[UserCard])
def my_friends(db: DbSession, user: CurrentUser, page: PaginationParams) -> Page[UserCard]:
    items, total = friend_service.friends_of(db, user, user, page.limit, page.offset)
    return Page(items=items, total=total, limit=page.limit, offset=page.offset,
                has_more=page.offset + len(items) < total)


@router.get("/requests", response_model=FriendRequestsOut)
def requests(db: DbSession, user: CurrentUser) -> FriendRequestsOut:
    incoming = [
        FriendRequestOut(id=row.id, user=profile_service.card_for(db, other, user), created_at=row.created_at)
        for row, other in friend_service.incoming_requests(db, user)
    ]
    outgoing = [
        FriendRequestOut(id=row.id, user=profile_service.card_for(db, other, user), created_at=row.created_at)
        for row, other in friend_service.outgoing_requests(db, user)
    ]
    return FriendRequestsOut(incoming=incoming, outgoing=outgoing)


@router.post("/requests", response_model=FriendRequestOut, status_code=201)
def send_request(payload: FriendRequestCreate, db: DbSession, user: CurrentUser) -> FriendRequestOut:
    target = _target(payload.username, db, user)
    row = friend_service.send_request(db, user, target)
    other_id = row.addressee_id if row.requester_id == user.id else row.requester_id
    other = db.get(User, other_id)
    return FriendRequestOut(
        id=row.id,
        user=profile_service.card_for(db, other, user),
        created_at=row.created_at,
    )


@router.post("/requests/{request_id}/accept", response_model=Message)
def accept(request_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Message:
    row = friend_service.get_request(db, user, request_id)
    friend_service.respond(db, user, row, accept=True)
    return Message(message="Friend request accepted")


@router.post("/requests/{request_id}/decline", response_model=Message)
def decline(request_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Message:
    row = friend_service.get_request(db, user, request_id)
    friend_service.respond(db, user, row, accept=False)
    return Message(message="Friend request declined")


@router.delete("/{username}", response_model=Message)
def unfriend(username: str, db: DbSession, user: CurrentUser) -> Message:
    target = _target(username, db, user)
    friend_service.remove_friend(db, user, target)
    return Message(message="Removed from friends")


@router.get("/{username}", response_model=Page[UserCard])
def friends_of_user(
    username: str,
    db: DbSession,
    viewer: OptionalUser,
    page: PaginationParams,
) -> Page[UserCard]:
    target = _target(username, db, viewer)
    items, total = friend_service.friends_of(db, target, viewer, page.limit, page.offset)
    return Page(items=items, total=total, limit=page.limit, offset=page.offset,
                has_more=page.offset + len(items) < total)


__all__ = ["router"]
