"""Public legal documents, and the record of what each account accepted."""

from __future__ import annotations

from datetime import timezone

from fastapi import APIRouter, Query, Request

from app.api.deps import CurrentUser, DbSession, request_meta
from app.schemas.common import Message
from app.schemas.legal import (
    LegalAcceptanceOut,
    LegalAcceptIn,
    LegalDocumentOut,
    LegalDocumentSummary,
    PendingLegalOut,
)
from app.services import legal as legal_service

router = APIRouter(tags=["legal"])


@router.get("/legal", response_model=list[LegalDocumentSummary])
def list_documents(db: DbSession, language: str = Query("en", pattern="^(en|ar)$")) -> list[LegalDocumentSummary]:
    return [LegalDocumentSummary(**row) for row in legal_service.index(db, language)]


@router.get("/legal/{kind}", response_model=LegalDocumentOut)
def read_document(
    kind: str, db: DbSession, language: str = Query("en", pattern="^(en|ar)$")
) -> LegalDocumentOut:
    row = legal_service.current(db, kind, language)
    return LegalDocumentOut(
        kind=row.kind, version=row.version, title=row.title, body=row.body,
        published_at=row.published_at, requires_acceptance=row.requires_acceptance,
    )


@router.get("/me/legal", response_model=PendingLegalOut)
def my_legal_state(db: DbSession, user: CurrentUser) -> PendingLegalOut:
    return PendingLegalOut(
        accepted=legal_service.accepted(db, user),
        pending=[LegalDocumentSummary(**row) for row in legal_service.pending(db, user)],
    )


@router.post("/legal/{kind}/accept", response_model=LegalAcceptanceOut)
def accept_document(
    kind: str, payload: LegalAcceptIn, request: Request, db: DbSession, user: CurrentUser
) -> LegalAcceptanceOut:
    ip, user_agent = request_meta(request)
    row = legal_service.accept(db, user, kind, payload.version, ip=ip, user_agent=user_agent)
    db.commit()
    # Always the same instant in the same form, whether it came from memory or the database.
    return LegalAcceptanceOut(
        kind=row.kind, version=row.version, accepted_at=row.accepted_at.astimezone(timezone.utc)
    )


@router.post("/legal/accept-all", response_model=Message)
def accept_all(request: Request, db: DbSession, user: CurrentUser) -> Message:
    """Accept every document that is waiting, at the version this server publishes."""
    ip, user_agent = request_meta(request)
    for row in legal_service.pending(db, user):
        legal_service.accept(db, user, row["kind"], row["version"], ip=ip, user_agent=user_agent)
    db.commit()
    return Message(message="Accepted")
