"""Email delivery through a pluggable backend, with every message recorded."""

from __future__ import annotations

import logging
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import EmailOutbox

logger = logging.getLogger("bsocial.email")


def _send_smtp(to: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as client:
        if settings.smtp_starttls:
            client.starttls()
        if settings.smtp_username:
            client.login(settings.smtp_username, settings.smtp_password)
        client.send_message(message)


def send_email(
    db: Session,
    *,
    to: str,
    subject: str,
    body: str,
    meta: dict[str, Any] | None = None,
) -> EmailOutbox:
    record = EmailOutbox(to_address=to, subject=subject, body=body, meta=meta)
    db.add(record)
    db.flush()
    if settings.email_backend == "smtp" and settings.smtp_host:
        try:
            _send_smtp(to, subject, body)
            record.sent_at = datetime.now(timezone.utc)
        except Exception as exc:  # noqa: BLE001 - delivery failures are recorded, not raised
            record.error = str(exc)[:2000]
            logger.error("email_delivery_failed", extra={"to": to, "error": str(exc)})
    else:
        record.sent_at = datetime.now(timezone.utc)
        logger.info("email_console", extra={"to": to, "subject": subject, "body": body})
    return record


def verification_email(display_name: str, link: str) -> tuple[str, str]:
    subject = "Confirm your Bsocial email"
    body = (
        f"Hi {display_name},\n\n"
        f"Confirm your Bsocial account by opening this link:\n{link}\n\n"
        "The link expires in 60 minutes. If you did not create this account, ignore this email.\n\n"
        "— Bsocial, Connect. Share. Belong."
    )
    return subject, body


def password_reset_email(display_name: str, link: str) -> tuple[str, str]:
    subject = "Reset your Bsocial password"
    body = (
        f"Hi {display_name},\n\n"
        f"Reset your password with this link:\n{link}\n\n"
        "The link expires in 30 minutes. If you did not request it, ignore this email and your "
        "password stays unchanged.\n\n— Bsocial, Connect. Share. Belong."
    )
    return subject, body
