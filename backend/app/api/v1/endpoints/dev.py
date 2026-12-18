"""Development-only helpers. Never mounted in production."""

from __future__ import annotations

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import DbSession
from app.models import EmailOutbox

router = APIRouter(prefix="/dev", tags=["dev"])


@router.get("/outbox")
def outbox(db: DbSession, limit: int = Query(default=10, ge=1, le=50)) -> list[dict]:
    rows = list(db.scalars(select(EmailOutbox).order_by(EmailOutbox.created_at.desc()).limit(limit)))
    return [
        {
            "id": str(row.id),
            "to": row.to_address,
            "subject": row.subject,
            "body": row.body,
            "meta": row.meta,
            "sent_at": row.sent_at.isoformat() if row.sent_at else None,
            "error": row.error,
        }
        for row in rows
    ]
