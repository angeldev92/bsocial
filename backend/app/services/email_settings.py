"""The email configuration an administrator can change from the dashboard.

Only the values that decide how mail leaves the server live here. The outbox, the message
bodies and the templates stay where they were.

The SMTP password is stored encrypted with the deployment's ``SECRET_KEY`` and is never
returned by any endpoint: the dashboard reports whether one is stored, not what it is. An
empty password on save means "keep the stored one", which is what lets an administrator
change the host without retyping a password they cannot read.

Every value falls back to the environment when it is not set here, so an operator who
prefers a plain ``.env`` keeps working without opening the dashboard at all.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings as app_settings
from app.core.errors import ValidationError
from app.core.security import decrypt_secret, encrypt_secret
from app.services.platform_settings import PlatformSetting

PREFIX = "email_"
ENCRYPTIONS: tuple[str, ...] = ("starttls", "ssl", "none")
_ADDRESS = re.compile(r"^[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+$")
_DEFAULT_PORT = 587
_DEFAULT_ENCRYPTION = "starttls"


@dataclass(frozen=True)
class EmailConfig:
    """The configuration in effect right now, after the environment fallback."""

    backend: Literal["smtp", "console"]
    source: Literal["dashboard", "environment", "console"]
    host: str = ""
    port: int = 0
    username: str = ""
    password: str = ""
    encryption: str = "none"
    from_name: str = ""
    from_address: str = ""


def _rows(db: Session) -> dict[str, str]:
    rows = db.scalars(select(PlatformSetting).where(PlatformSetting.key.like(f"{PREFIX}%")))
    return {row.key: row.value for row in rows}


def _decode(stored: dict[str, str]) -> dict[str, Any]:
    encrypted = stored.get(f"{PREFIX}password") or ""
    password = decrypt_secret(encrypted) if encrypted else None
    port = stored.get(f"{PREFIX}port") or str(_DEFAULT_PORT)
    try:
        port_value = int(port)
    except ValueError:
        port_value = _DEFAULT_PORT
    encryption = stored.get(f"{PREFIX}encryption") or _DEFAULT_ENCRYPTION
    return {
        "host": stored.get(f"{PREFIX}host") or "",
        "port": port_value,
        "username": stored.get(f"{PREFIX}username") or "",
        # A password that no longer decrypts (the SECRET_KEY changed) reads as not set:
        # the administrator can enter it again, and nothing pretends to be configured.
        "password": password or "",
        "password_set": bool(password),
        "encryption": encryption if encryption in ENCRYPTIONS else _DEFAULT_ENCRYPTION,
        "from_name": stored.get(f"{PREFIX}from_name") or "",
        "from_address": stored.get(f"{PREFIX}from_address") or "",
    }


def values(db: Session) -> dict[str, Any]:
    """The stored values, with the password decrypted for internal use only."""
    return _decode(_rows(db))


def _clean_text(field: str, value: Any, *, limit: int) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be text")
    cleaned = value.strip()
    if len(cleaned) > limit:
        raise ValidationError(f"{field} must be at most {limit} characters")
    # A newline in a header value is how a message gets a header nobody wrote.
    if "\r" in cleaned or "\n" in cleaned:
        raise ValidationError(f"{field} must not contain line breaks")
    return cleaned


def _validate(field: str, value: Any) -> Any:
    if field == "host":
        host = _clean_text("Host", value, limit=255)
        if "://" in host or "/" in host or " " in host:
            raise ValidationError("Host is a server name or address, without a scheme or a path")
        return host
    if field == "port":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationError("Port must be a whole number")
        if not 1 <= value <= 65535:
            raise ValidationError("Port must be between 1 and 65535")
        return value
    if field == "username":
        return _clean_text("Username", value, limit=255)
    if field == "password":
        if not isinstance(value, str):
            raise ValidationError("Password must be text")
        if len(value) > 256:
            raise ValidationError("Password must be at most 256 characters")
        if "\r" in value or "\n" in value:
            raise ValidationError("Password must not contain line breaks")
        return value
    if field == "encryption":
        if value not in ENCRYPTIONS:
            raise ValidationError("Encryption must be starttls, ssl or none")
        return value
    if field == "from_name":
        return _clean_text("Sender name", value, limit=120)
    if field == "from_address":
        address = _clean_text("Sender address", value, limit=254)
        if address and not _ADDRESS.match(address):
            raise ValidationError("Sender address must be a single email address")
        return address
    raise ValidationError(f"Unknown email setting: {field}")


def update(db: Session, changes: dict[str, Any], *, actor_id: uuid.UUID | None) -> list[str]:
    """Apply the fields that were sent; return the names that changed.

    ``None`` means "not sent" and leaves the stored value alone. An empty password means
    the same thing, because the dashboard can never show the stored one to retype.
    """
    applied: list[str] = []
    now = datetime.now(timezone.utc)
    for field, raw in changes.items():
        if raw is None:
            continue
        if field == "password" and raw == "":
            continue
        value = _validate(field, raw)
        if field == "password":
            encoded = encrypt_secret(value)
        elif field == "port":
            encoded = str(value)
        else:
            encoded = value
        key = f"{PREFIX}{field}"
        row = db.scalar(select(PlatformSetting).where(PlatformSetting.key == key))
        if row is None:
            db.add(PlatformSetting(key=key, value=encoded, updated_by=actor_id, updated_at=now))
        else:
            row.value = encoded
            row.updated_by = actor_id
            row.updated_at = now
        applied.append(field)
    db.flush()
    return applied


def _parse_from(value: str) -> tuple[str, str]:
    """Split ``Name <address>`` into its parts; a bare address gets the app name."""
    match = re.match(r"^\s*(.*?)\s*<\s*([^>]+)\s*>\s*$", value or "")
    if match:
        name = match.group(1) or app_settings.app_name
        return name, match.group(2).strip()
    return app_settings.app_name, (value or "").strip()


def resolve(db: Session) -> EmailConfig:
    """The configuration in effect: the dashboard first, the environment second."""
    stored = values(db)
    env_name, env_address = _parse_from(app_settings.email_from)
    from_name = stored["from_name"] or env_name
    from_address = stored["from_address"] or env_address
    if stored["host"]:
        return EmailConfig(
            backend="smtp",
            source="dashboard",
            host=stored["host"],
            port=stored["port"],
            username=stored["username"],
            password=stored["password"],
            encryption=stored["encryption"],
            from_name=from_name,
            from_address=from_address,
        )
    if app_settings.email_backend == "smtp" and app_settings.smtp_host:
        return EmailConfig(
            backend="smtp",
            source="environment",
            host=app_settings.smtp_host,
            port=app_settings.smtp_port,
            username=app_settings.smtp_username,
            password=app_settings.smtp_password,
            encryption="starttls" if app_settings.smtp_starttls else "none",
            from_name=from_name,
            from_address=from_address,
        )
    return EmailConfig(
        backend="console",
        source="console",
        from_name=from_name,
        from_address=from_address,
    )


def payload(db: Session) -> dict[str, Any]:
    """What the dashboard may see: everything except the password itself."""
    stored = values(db)
    config = resolve(db)
    return {
        "host": stored["host"],
        "port": stored["port"],
        "username": stored["username"],
        "password_set": stored["password_set"],
        "encryption": stored["encryption"],
        "from_name": stored["from_name"],
        "from_address": stored["from_address"],
        "source": config.source,
        "configured": config.backend == "smtp",
        "env_available": bool(app_settings.smtp_host) and app_settings.email_backend == "smtp",
    }


__all__ = ["EmailConfig", "ENCRYPTIONS", "payload", "resolve", "update", "values"]
