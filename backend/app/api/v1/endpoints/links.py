"""Link previews: the title, description and image a page gives about itself."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.core.rate_limit import enforce
from app.services import link_preview as preview_service

router = APIRouter(prefix="/links", tags=["links"])


class PreviewRequest(BaseModel):
    url: str = Field(min_length=4, max_length=1000)


class PreviewOut(BaseModel):
    url: str
    title: str
    description: str
    image_url: str | None = None
    site_name: str | None = None


@router.post("/preview", response_model=PreviewOut)
def preview(payload: PreviewRequest, db: DbSession, user: CurrentUser) -> PreviewOut:
    """Signed in only, and rate limited: fetching someone else's page is not free."""
    enforce(f"link-preview:{user.id}", limit=settings.rate_limit_link_preview_per_hour, window_seconds=3600)
    data = preview_service.preview(db, payload.url)
    db.commit()
    return PreviewOut(**data)
