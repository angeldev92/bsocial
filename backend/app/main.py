"""FastAPI application factory for the Bsocial API."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from app import __version__
from app.api.v1.endpoints import dev as dev_endpoints
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import GlobalRateLimitMiddleware, RequestContextMiddleware, SecurityHeadersMiddleware


@asynccontextmanager
async def lifespan(_: FastAPI):
    from app.services import media as media_service

    media_service.storage  # noqa: B018 - ensures the storage root exists
    yield


def dev_routes_enabled() -> bool:
    """Development helpers exist everywhere except production, and nowhere else."""
    return not settings.is_production


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(
        title="Bsocial API",
        description="A modern, open-source social network platform.",
        version=__version__,
        docs_url=None if settings.is_production else "/api/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/api/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(GlobalRateLimitMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.trusted_hosts + ["*"] if not settings.is_production else settings.trusted_hosts,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["authorization", "content-type", "x-csrf", "x-request-id"],
        expose_headers=["x-request-id"],
    )

    register_error_handlers(app)
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    if dev_routes_enabled():
        app.include_router(dev_endpoints.router, prefix=settings.api_v1_prefix)

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {"service": settings.app_name, "version": __version__, "docs": "/api/docs"}

    return app


app = create_app()
