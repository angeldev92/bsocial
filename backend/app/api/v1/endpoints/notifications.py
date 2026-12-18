"""In-app notifications and their preferences."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.models.enums import NotificationType
from app.schemas.common import Message
from app.schemas.notifications import (
    NotificationOut,
    NotificationPage,
    PreferenceOut,
    PreferenceUpdate,
    UnreadCount,
)
from app.services import notifications as notification_service
from app.services import profiles as profile_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


def _out(db: DbSession, viewer, rows) -> list[NotificationOut]:
    from app.models import User

    out: list[NotificationOut] = []
    for row in rows:
        actor = db.get(User, row.actor_id) if row.actor_id else None
        out.append(
            NotificationOut(
                id=row.id,
                type=row.type,
                actor=profile_service.card_for(db, actor, viewer) if actor else None,
                target_type=row.target_type,
                target_id=row.target_id,
                payload=row.payload,
                read_at=row.read_at,
                created_at=row.created_at,
            )
        )
    return out


@router.get("", response_model=NotificationPage)
def list_notifications(
    db: DbSession,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=notification_service.MAX_PAGE)] = 20,
    offset: Annotated[int, Query(ge=0, le=10000)] = 0,
    unread: bool = False,
) -> NotificationPage:
    rows, total = notification_service.list_notifications(db, user, limit=limit, offset=offset, unread_only=unread)
    return NotificationPage(
        items=_out(db, user, rows),
        total=total,
        unread=notification_service.unread_count(db, user),
        limit=limit,
        offset=offset,
        has_more=offset + len(rows) < total,
    )


@router.get("/unread-count", response_model=UnreadCount)
def unread_count(db: DbSession, user: CurrentUser) -> UnreadCount:
    return UnreadCount(unread=notification_service.unread_count(db, user))


@router.post("/read-all", response_model=Message)
def read_all(db: DbSession, user: CurrentUser) -> Message:
    count = notification_service.mark_all_read(db, user)
    return Message(message=f"{count} notifications marked as read")


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: uuid.UUID, db: DbSession, user: CurrentUser) -> NotificationOut:
    row = notification_service.mark_read(db, user, notification_id)
    return _out(db, user, [row])[0]


@router.get("/preferences", response_model=list[PreferenceOut])
def preferences(db: DbSession, user: CurrentUser) -> list[PreferenceOut]:
    current = notification_service.get_preferences(db, user)
    return [
        PreferenceOut(type=kind, in_app=values["in_app"], email=values["email"])
        for kind, values in current.items()
    ]


@router.patch("/preferences/{kind}", response_model=PreferenceOut)
def update_preference(
    kind: NotificationType, payload: PreferenceUpdate, db: DbSession, user: CurrentUser
) -> PreferenceOut:
    notification_service.set_preference(db, user, kind, in_app=payload.in_app, email=payload.email)
    current = notification_service.get_preferences(db, user)[kind]
    return PreferenceOut(type=kind, in_app=current["in_app"], email=current["email"])


__all__ = ["router"]
