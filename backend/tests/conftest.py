"""Test configuration: real PostgreSQL, isolated per test, deterministic settings."""

from __future__ import annotations

import os
import tempfile
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
MEDIA_DIR = tempfile.mkdtemp(prefix="bsocial-media-")

os.environ.setdefault("BSOCIAL_PG_DIR", "/tmp/bsocial-pg")
os.environ["ENVIRONMENT"] = "test"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256-signing"
os.environ["MEDIA_ROOT"] = MEDIA_DIR
os.environ["PUBLIC_BASE_URL"] = "http://testserver"
os.environ["LOG_JSON"] = "false"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["RATE_LIMIT_ENABLED"] = "true"
os.environ["RATE_LIMIT_GLOBAL_PER_MINUTE"] = "100000"
os.environ["RATE_LIMIT_LOGIN_PER_MINUTE"] = "1000"
os.environ["RATE_LIMIT_REGISTER_PER_HOUR"] = "1000"
os.environ["RATE_LIMIT_PASSWORD_RESET_PER_HOUR"] = "1000"
os.environ["RATE_LIMIT_UPLOAD_PER_HOUR"] = "1000"
os.environ["EMAIL_BACKEND"] = "console"


def _start_postgres() -> str:
    """Start the bundled PostgreSQL and return a SQLAlchemy URL for a fresh test DB."""
    import pgserver
    import psycopg

    server = pgserver.get_server(os.environ["BSOCIAL_PG_DIR"], cleanup_mode=None)
    server.ensure_postgres_running()
    uri = server.get_uri()
    admin = psycopg.connect(uri, autocommit=True)
    admin.execute("DROP DATABASE IF EXISTS bsocial_test WITH (FORCE)")
    admin.execute("CREATE DATABASE bsocial_test")
    admin.close()
    base, _, query = uri.partition("?")
    base = base.rsplit("/", 1)[0] + "/bsocial_test"
    return f"{base}?{query}" if query else base


def pytest_configure(config: pytest.Config) -> None:
    base_uri = _start_postgres()
    sqlalchemy_uri = base_uri.replace("postgresql://", "postgresql+psycopg://", 1)
    os.environ["DATABASE_URL"] = sqlalchemy_uri
    config._bsocial_db_url = sqlalchemy_uri  # type: ignore[attr-defined]

    from alembic.config import Config

    from alembic import command

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", sqlalchemy_uri)
    command.upgrade(alembic_cfg, "head")


@pytest.fixture(scope="session")
def app():
    from app.main import create_app

    return create_app()


@pytest.fixture()
def client(app) -> Iterator[object]:
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clean_database(app) -> Iterator[None]:
    from sqlalchemy import text

    from app.core.rate_limit import reset_all
    from app.db.session import engine

    yield
    reset_all()
    with engine.begin() as connection:
        tables = connection.execute(
            text(
                "SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename <> 'alembic_version'"
            )
        ).scalars().all()
        if tables:
            connection.execute(text(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE"))


@pytest.fixture()
def db():
    from app.db.session import SessionLocal

    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"


def register_user(client, *, email: str | None = None, username: str | None = None,
                  password: str = "Str0ngPassw0rd!", display_name: str = "Test Person") -> dict:
    suffix = uuid.uuid4().hex[:8]
    payload = {
        "email": email or f"user-{suffix}@example.com",
        "username": username or f"user{suffix}",
        "display_name": display_name,
        "password": password,
    }
    response = client.post("/api/v1/auth/register", json=payload, headers={"user-agent": USER_AGENT})
    assert response.status_code == 201, response.text
    body = response.json()
    body["password"] = password
    body["_payload"] = payload
    return body


def befriend(client, a: dict, b: dict) -> None:
    """Make two accounts friends through the real request/accept endpoints."""
    sent = client.post(
        "/api/v1/friends/requests",
        json={"username": b["user"]["username"]},
        headers=auth_headers(a["access_token"]),
    )
    assert sent.status_code in (200, 201), sent.text
    requests = client.get("/api/v1/friends/requests", headers=auth_headers(b["access_token"])).json()
    incoming = requests.get("incoming", requests) if isinstance(requests, dict) else requests
    request_id = incoming[0]["id"]
    accepted = client.post(
        f"/api/v1/friends/requests/{request_id}/accept", headers=auth_headers(b["access_token"])
    )
    assert accepted.status_code == 200, accepted.text


def auth_headers(token: str) -> dict[str, str]:
    return {"authorization": f"Bearer {token}", "user-agent": USER_AGENT}


@pytest.fixture()
def user(client) -> dict:
    return register_user(client)


@pytest.fixture()
def second_user(client) -> dict:
    return register_user(client, display_name="Second Person")


def make_admin(db, user_id) -> None:
    from app.models import User
    from app.models.enums import UserRole

    user = db.get(User, user_id)
    user.role = UserRole.ADMIN
    db.commit()


@pytest.fixture()
def admin(client, db) -> dict:
    account = register_user(client, display_name="Admin Person")
    make_admin(db, uuid.UUID(account["user"]["id"]))
    # Re-login so the access token carries the admin role claim.
    response = client.post(
        "/api/v1/auth/login",
        json={"email": account["_payload"]["email"], "password": account["password"]},
        headers={"user-agent": USER_AGENT},
    )
    assert response.status_code == 200, response.text
    return response.json()


def png_bytes(width: int = 800, height: int = 600, colour=(120, 60, 220)) -> bytes:
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (width, height), colour).save(buffer, format="PNG")
    return buffer.getvalue()


def mp4_bytes(size: int = 4096) -> bytes:
    """A byte blob that carries a real MP4 `ftyp` box and nothing else.

    The backend never decodes video, so the container signature is the contract:
    the stored mime type must come from these bytes, not from the filename.
    """
    header = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"
    return header + b"\x00" * max(0, size - len(header))


def webm_bytes(size: int = 4096) -> bytes:
    header = b"\x1a\x45\xdf\xa3"
    return header + b"\x00" * max(0, size - len(header))
