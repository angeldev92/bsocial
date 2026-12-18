"""One-time email tokens (address verification, password reset)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.core.security import random_token, token_fingerprint
from app.models import EmailToken, User
from app.models.enums import EmailTokenPurpose


def issue(db: Session, user: User, purpose: EmailTokenPurpose, ttl_minutes: int) -> str:
    # Invalidate previous unused tokens of the same purpose.
    for old in db.scalars(
        select(EmailToken).where(
            EmailToken.user_id == user.id, EmailToken.purpose == purpose, EmailToken.used_at.is_(None)
        )
    ):
        old.used_at = datetime.now(timezone.utc)
    raw = random_token(32)
    db.add(
        EmailToken(
            user_id=user.id,
            purpose=purpose,
            token_hash=token_fingerprint(raw),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes),
        )
    )
    db.flush()
    return raw


def consume(db: Session, raw_token: str, purpose: EmailTokenPurpose) -> EmailToken:
    token = db.scalar(select(EmailToken).where(EmailToken.token_hash == token_fingerprint(raw_token)))
    if token is None or token.purpose != purpose:
        raise ValidationError("This link is not valid")
    if token.used_at is not None:
        raise ValidationError("This link has already been used")
    expires_at = token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise ValidationError("This link has expired")
    token.used_at = datetime.now(timezone.utc)
    return token
