"""Reading legal documents and recording acceptance.

The text lives in the repository under app/legal, one markdown file per kind per
language, with a manifest that carries the version. Publishing is a deliberate
act: bump the version in the manifest, and everyone is asked to accept again.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationError
from app.models import LegalAcceptance, LegalDocument, User
from app.services import audit

LEGAL_ROOT = Path(__file__).resolve().parent.parent / "legal"
LANGUAGES = ("en", "ar")
FALLBACK_LANGUAGE = "en"


@lru_cache(maxsize=1)
def manifest() -> dict:
    return json.loads((LEGAL_ROOT / "manifest.json").read_text(encoding="utf-8"))


def kinds() -> list[str]:
    return [document["kind"] for document in manifest()["documents"]]


def _entry(kind: str) -> dict:
    for document in manifest()["documents"]:
        if document["kind"] == kind:
            return document
    raise NotFoundError("No such document")


def _read(kind: str, language: str) -> str | None:
    path = LEGAL_ROOT / language / f"{kind}.md"
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def seed(db: Session) -> int:
    """Publish anything in the manifest that the database does not have yet."""
    published = 0
    for document in manifest()["documents"]:
        for language in LANGUAGES:
            body = _read(document["kind"], language)
            if body is None:
                continue
            exists = db.scalar(
                select(LegalDocument).where(
                    LegalDocument.kind == document["kind"],
                    LegalDocument.language == language,
                    LegalDocument.version == document["version"],
                )
            )
            if exists is not None:
                continue
            db.add(
                LegalDocument(
                    kind=document["kind"],
                    language=language,
                    version=document["version"],
                    title=document["title"][language],
                    body=body,
                    requires_acceptance=document.get("requires_acceptance", True),
                    published_at=datetime.now(timezone.utc),
                )
            )
            published += 1
    if published:
        db.flush()
    return published


def current(db: Session, kind: str, language: str = FALLBACK_LANGUAGE) -> LegalDocument:
    entry = _entry(kind)
    wanted = language if language in LANGUAGES else FALLBACK_LANGUAGE
    row = db.scalar(
        select(LegalDocument).where(
            LegalDocument.kind == kind,
            LegalDocument.language == wanted,
            LegalDocument.version == entry["version"],
        )
    )
    if row is None:
        # A fresh install before the first seed: publish from the repository.
        seed(db)
        row = db.scalar(
            select(LegalDocument).where(
                LegalDocument.kind == kind,
                LegalDocument.language == wanted,
                LegalDocument.version == entry["version"],
            )
        )
    if row is None:
        raise NotFoundError("This document is not published on this server")
    return row


def index(db: Session, language: str = FALLBACK_LANGUAGE) -> list[dict]:
    rows = []
    for kind in kinds():
        entry = _entry(kind)
        rows.append(
            {
                "kind": kind,
                "version": entry["version"],
                "title": entry["title"].get(language, entry["title"][FALLBACK_LANGUAGE]),
                "requires_acceptance": entry.get("requires_acceptance", True),
            }
        )
    return rows


def accepted(db: Session, user: User) -> dict[str, str]:
    rows = db.scalars(select(LegalAcceptance).where(LegalAcceptance.user_id == user.id)).all()
    return {row.kind: row.version for row in rows}


def pending(db: Session, user: User) -> list[dict]:
    """Documents whose current version this person has not accepted."""
    have = accepted(db, user)
    waiting = []
    for entry in manifest()["documents"]:
        if not entry.get("requires_acceptance", True):
            continue
        if have.get(entry["kind"]) == entry["version"]:
            continue
        waiting.append(
            {
                "kind": entry["kind"],
                "version": entry["version"],
                "title": entry["title"][FALLBACK_LANGUAGE],
            }
        )
    return waiting


def accept(db: Session, user: User, kind: str, version: str, *, ip: str | None = None,
           user_agent: str | None = None) -> LegalAcceptance:
    entry = _entry(kind)
    if version != entry["version"]:
        raise ValidationError("This is not the version that is currently published")
    existing = db.scalar(
        select(LegalAcceptance).where(
            LegalAcceptance.user_id == user.id,
            LegalAcceptance.kind == kind,
            LegalAcceptance.version == version,
        )
    )
    if existing is not None:
        return existing
    row = LegalAcceptance(
        user_id=user.id,
        kind=kind,
        version=version,
        accepted_at=datetime.now(timezone.utc),
        ip_address=ip,
        user_agent=(user_agent or "")[:300] or None,
    )
    db.add(row)
    db.flush()
    audit.record(db, action="legal.accepted", actor_id=user.id, target_type="user", target_id=user.id,
                 metadata={"kind": kind, "version": version}, ip_address=ip, user_agent=user_agent)
    return row
