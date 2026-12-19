"""Sign in with Facebook, and the callbacks Meta requires."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from app.api.v1.endpoints.auth import _set_refresh_cookie
from app.core.config import settings
from app.api.deps import CurrentUser, DbSession
from app.core.rate_limit import enforce
from app.schemas.auth import TokenResponse
from app.schemas.common import Message
from app.schemas.oauth import (
    DataDeletionIn,
    DataDeletionOut,
    FacebookCallbackIn,
    FacebookStartOut,
    LinkedAccountOut,
)
from app.services import facebook as facebook_service
from app.services import profiles as profile_service

router = APIRouter(tags=["facebook"])


@router.get("/auth/facebook/status")
def facebook_status() -> dict:
    """Whether the button should exist at all."""
    return {"configured": facebook_service.configured()}


@router.get("/auth/facebook/start", response_model=FacebookStartOut)
def facebook_start(db: DbSession, request: Request, redirect_to: str | None = None) -> FacebookStartOut:
    ip = request.client.host if request.client else "unknown"
    enforce(f"oauth-start:{ip}", limit=30, window_seconds=3600)
    return FacebookStartOut(**facebook_service.start(db, redirect_to=redirect_to))


@router.post("/auth/facebook/callback", response_model=TokenResponse)
def facebook_callback(
    payload: FacebookCallbackIn, request: Request, response: Response, db: DbSession
) -> TokenResponse:
    ip = request.client.host if request.client else "unknown"
    user_agent = request.headers.get("user-agent")
    enforce(f"oauth-callback:{ip}", limit=30, window_seconds=3600)
    result = facebook_service.finish(
        db, code=payload.code, state=payload.state, ip=ip, user_agent=user_agent
    )
    db.commit()
    _set_refresh_cookie(response, result.refresh_token, result.refresh_expires_in)
    return TokenResponse(
        access_token=result.access_token,
        expires_in=result.expires_in,
        user=profile_service.me_out(db, result.user),
    )


@router.get("/me/linked-accounts", response_model=list[LinkedAccountOut])
def linked_accounts(db: DbSession, user: CurrentUser) -> list[LinkedAccountOut]:
    return [LinkedAccountOut(**row) for row in facebook_service.linked_accounts(db, user)]


@router.delete("/me/linked-accounts/facebook", response_model=Message)
def unlink_facebook(db: DbSession, user: CurrentUser) -> Message:
    facebook_service.unlink(db, user)
    db.commit()
    return Message(message="Facebook unlinked")


@router.post("/auth/facebook/data-deletion", response_model=DataDeletionOut)
def facebook_data_deletion(payload: DataDeletionIn, db: DbSession) -> DataDeletionOut:
    """Meta calls this when someone removes the app; the account must really go."""
    result = facebook_service.data_deletion(db, payload.signed_request)
    db.commit()
    return DataDeletionOut(**result)


@router.get("/auth/facebook/privacy")
def facebook_privacy_note() -> dict:
    return {
        "policy_url": f"{settings.public_base_url}/privacy",
        "data_deletion_url": f"{settings.public_base_url}/data-deletion",
    }
