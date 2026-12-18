"""Creating and reading in-app notifications.

A notification is only ever created for a real event, never for the actor's own
action, never across a block, and never when the recipient switched that type off.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Notification, NotificationPreference, User
from app.models.enums import NotificationType
from app.services import profiles as profile_service

MAX_PAGE = 30


def preference_enabled(db: Session, user_id: uuid.UUID, kind: NotificationType) -> bool:
    """Default is on: only an explicit row can turn a type off."""
    row = db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == user_id, NotificationPreference.type == kind
        )
    )
    return True if row is None else row.in_app


def notify(
    db: Session,
    *,
    recipient_id: uuid.UUID,
    kind: NotificationType,
    actor_id: uuid.UUID | None = None,
    target_type: str | None = None,
    target_id: uuid.UUID | None = None,
    payload: dict | None = None,
) -> Notification | None:
    """Create a notification, or return None when it should not exist."""
    if actor_id is not None:
        if actor_id == recipient_id:
            return None  # nobody needs to be told about their own action
        if profile_service.is_blocked_between(db, actor_id, recipient_id):
            return None
    recipient = db.get(User, recipient_id)
    if recipient is None or recipient.status.value != "active":
        return None
    if not preference_enabled(db, recipient_id, kind):
        return None

    notification = Notification(
        user_id=recipient_id,
        actor_id=actor_id,
        type=kind,
        target_type=target_type,
        target_id=target_id,
        payload=payload,
    )
    db.add(notification)
    db.flush()
    return notification


def list_notifications(
    db: Session, user: User, *, limit: int = 20, offset: int = 0, unread_only: bool = False
) -> tuple[list[Notification], int]:
    limit = max(1, min(limit, MAX_PAGE))
    conditions = [Notification.user_id == user.id]
    if unread_only:
        conditions.append(Notification.read_at.is_(None))
    total = int(db.scalar(select(func.count()).select_from(Notification).where(*conditions)) or 0)
    rows = list(
        db.scalars(
            select(Notification)
            .where(*conditions)
            .order_by(Notification.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return rows, total


def unread_count(db: Session, user: User) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        )
        or 0
    )


def get_own(db: Session, user: User, notification_id: uuid.UUID) -> Notification:
    notification = db.get(Notification, notification_id)
    if notification is None or notification.user_id != user.id:
        raise NotFoundError("Notification not found")
    return notification


def mark_read(db: Session, user: User, notification_id: uuid.UUID) -> Notification:
    notification = get_own(db, user, notification_id)
    if notification.read_at is None:
        notification.read_at = datetime.now(timezone.utc)
        db.flush()
    return notification


def mark_all_read(db: Session, user: User) -> int:
    result = db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(timezone.utc))
    )
    db.flush()
    return int(result.rowcount or 0)


def get_preferences(db: Session, user: User) -> dict[NotificationType, dict[str, bool]]:
    rows = {
        row.type: row
        for row in db.scalars(select(NotificationPreference).where(NotificationPreference.user_id == user.id))
    }
    return {
        kind: {
            "in_app": rows[kind].in_app if kind in rows else True,
            "email": rows[kind].email if kind in rows else False,
        }
        for kind in NotificationType
    }


def set_preference(
    db: Session, user: User, kind: NotificationType, *, in_app: bool | None = None, email: bool | None = None
) -> None:
    row = db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == user.id, NotificationPreference.type == kind
        )
    )
    if row is None:
        row = NotificationPreference(
            user_id=user.id, type=kind, in_app=True if in_app is None else in_app, email=bool(email)
        )
        db.add(row)
    else:
        if in_app is not None:
            row.in_app = in_app
        if email is not None:
            row.email = email
    db.flush()
