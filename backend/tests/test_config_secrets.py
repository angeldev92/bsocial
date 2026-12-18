"""The application must refuse to start with a published placeholder secret.

A 33-character placeholder passes the length check but is public knowledge: anyone
could forge access tokens and decrypt stored TOTP secrets with it.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings

PLACEHOLDERS = [
    "change-me-to-a-long-random-string",
    "dev-only-insecure-secret-change-me-please-32chars",
    "changeme-changeme-changeme-changeme",
    "insecure-secret-key-for-development-only",
    "your-secret-key-goes-here-please-replace-me",
    "example-secret-key-example-secret-key",
]


@pytest.mark.parametrize("value", PLACEHOLDERS)
def test_placeholder_secret_is_rejected(value):
    with pytest.raises(ValidationError):
        Settings(secret_key=value, _env_file=None)


def test_short_secret_is_rejected():
    with pytest.raises(ValidationError):
        Settings(secret_key="too-short", _env_file=None)


def test_real_secret_is_accepted():
    settings = Settings(
        secret_key="n7Q2fZ1sWc9rTb4yHk6Lm3Px8Vd5Ja0E-uRgSiCoNw", _env_file=None
    )
    assert len(settings.secret_key) >= 32


def test_env_example_does_not_ship_a_secret():
    from pathlib import Path

    example = Path(__file__).resolve().parents[2] / ".env.example"
    line = next(line for line in example.read_text().splitlines() if line.startswith("SECRET_KEY="))
    assert line.strip() == "SECRET_KEY=", "the example must not contain a usable placeholder key"


# --------------------------------------------------------------------------- lists
def test_comma_separated_lists_from_the_environment(monkeypatch):
    """docker-compose passes CORS_ORIGINS and TRUSTED_HOSTS as comma-separated strings.

    pydantic-settings tries to JSON-decode a list field before any validator runs, so
    without NoDecode a plain `http://host:8080` aborts startup inside Settings itself.
    That is exactly the value the compose file passes, so this has to work.
    """
    monkeypatch.setenv("SECRET_KEY", "n7Q2fZ1sWc9rTb4yHk6Lm3Px8Vd5Ja0E-uRgSiCoNw")
    monkeypatch.setenv("CORS_ORIGINS", "http://192.168.1.50:8080,http://localhost:8080")
    monkeypatch.setenv("TRUSTED_HOSTS", "192.168.1.50,localhost,127.0.0.1")
    settings = Settings(_env_file=None)
    assert settings.cors_origins == ["http://192.168.1.50:8080", "http://localhost:8080"]
    assert settings.trusted_hosts == ["192.168.1.50", "localhost", "127.0.0.1"]


def test_json_lists_still_work(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "n7Q2fZ1sWc9rTb4yHk6Lm3Px8Vd5Ja0E-uRgSiCoNw")
    monkeypatch.setenv("CORS_ORIGINS", '["http://a.example", "http://b.example"]')
    settings = Settings(_env_file=None)
    assert settings.cors_origins == ["http://a.example", "http://b.example"]


def test_a_single_origin_without_commas_works(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "n7Q2fZ1sWc9rTb4yHk6Lm3Px8Vd5Ja0E-uRgSiCoNw")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:8080")
    settings = Settings(_env_file=None)
    assert settings.cors_origins == ["http://localhost:8080"]
