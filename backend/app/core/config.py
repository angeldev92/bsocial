"""Application settings, loaded from the environment (12-factor)."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- identity -------------------------------------------------------
    app_name: str = "Bsocial"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    public_base_url: str = "http://localhost:5173"

    # --- secrets / tokens ----------------------------------------------
    # No default: the application refuses to start without a real secret.
    # Generate one with: python -c "import secrets; print(secrets.token_urlsafe(48))"
    secret_key: str = Field(min_length=32, description="Signing key for tokens and 2FA encryption")
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 30
    email_token_ttl_minutes: int = 60
    password_reset_ttl_minutes: int = 30
    refresh_cookie_name: str = "bsocial_refresh"
    refresh_cookie_secure: bool = False

    # --- database -------------------------------------------------------
    database_url: str = "postgresql+psycopg://bsocial:bsocial@localhost:5432/bsocial"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_echo: bool = False

    # --- http -----------------------------------------------------------
    # NoDecode: pydantic-settings would otherwise try to JSON-decode these before the
    # validator below runs, and the plain `a,b` form that docker-compose passes would
    # abort startup. `_split_list` accepts both `a,b` and a JSON array.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )
    trusted_hosts: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["localhost", "127.0.0.1", "testserver"]
    )
    security_headers_enabled: bool = True
    hsts_enabled: bool = False

    # --- rate limiting --------------------------------------------------
    rate_limit_enabled: bool = True
    rate_limit_login_per_minute: int = 10
    rate_limit_register_per_hour: int = 20
    rate_limit_password_reset_per_hour: int = 10
    rate_limit_upload_per_hour: int = 60
    rate_limit_link_preview_per_hour: int = 120
    rate_limit_reports_per_hour: int = 30
    rate_limit_messages_per_minute: int = 60
    rate_limit_global_per_minute: int = 600

    # --- media ----------------------------------------------------------
    media_root: str = "./var/media"
    media_max_upload_mb: int = 12
    media_max_video_mb: int = 60
    media_max_image_pixels: int = 40_000_000
    media_public_base_path: str = "/media"

    # --- email ----------------------------------------------------------
    email_backend: Literal["console", "smtp"] = "console"
    email_from: str = "Bsocial <no-reply@bsocial.local>"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = True

    # --- outside sign-in -------------------------------------------------
    # Empty means the feature is off and the API says so, rather than offering a
    # button that cannot work.
    facebook_app_id: str = ""
    facebook_app_secret: str = ""
    # Optional override. When empty the callback is derived from APP_BASE_URL, so a
    # deployment never carries a hard-coded host in the image or the repo.
    facebook_redirect_uri: str = ""
    facebook_graph_version: str = "v21.0"
    # The public address of the site, e.g. https://bsocial.example.net. Used for the
    # Facebook callback and any other link that has to point back at the browser.
    app_base_url: str = ""

    # --- misc -----------------------------------------------------------
    log_level: str = "INFO"
    log_json: bool = True
    seed_admin_email: str = ""

    @field_validator("secret_key")
    @classmethod
    def _reject_placeholder_secret(cls, value: str) -> str:
        """Refuse secrets that are published in documentation or example files.

        A placeholder that satisfies the length check is worse than no secret at all:
        it looks configured while anyone can forge tokens with it.
        """
        cleaned = value.strip()
        lowered = cleaned.lower()
        markers = (
            "change-me",
            "changeme",
            "change_me",
            "insecure",
            "dev-only",
            "dev_only",
            "placeholder",
            "your-secret",
            "example-secret",
            "please-change",
            "replace-me",
        )
        if any(marker in lowered for marker in markers):
            raise ValueError(
                "SECRET_KEY looks like a placeholder. Generate one with: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        if len(set(cleaned)) < 16:
            raise ValueError("SECRET_KEY has too little variety to be a real random secret")
        return cleaned

    @property
    def facebook_callback_url(self) -> str:
        """The redirect URI registered with Meta.

        An explicit FACEBOOK_REDIRECT_URI wins; otherwise it is the site base plus the
        callback path the frontend serves. Deriving it means the same image works on
        localhost and on the real host with nothing but APP_BASE_URL set.
        """
        if self.facebook_redirect_uri:
            return self.facebook_redirect_uri
        base = (self.app_base_url or self.public_base_url).rstrip("/")
        return f"{base}/auth/facebook/callback"

    @field_validator("cors_origins", "trusted_hosts", mode="before")
    @classmethod
    def _split_list(cls, value):
        if isinstance(value, str):
            value = value.strip()
            if value.startswith("["):
                return json.loads(value)
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def is_test(self) -> bool:
        return self.environment == "test"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
