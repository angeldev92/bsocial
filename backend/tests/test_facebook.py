"""Sign in with Facebook: state, linking, and the data-deletion callback."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models import OAuthAccount, User
from app.services import facebook as facebook_service
from tests.conftest import auth_headers, register_user


@pytest.fixture
def facebook(monkeypatch):
    monkeypatch.setattr(settings, "facebook_app_id", "app-id")
    monkeypatch.setattr(settings, "facebook_app_secret", "app-secret")
    monkeypatch.setattr(settings, "facebook_redirect_uri", "https://bsocial.test/api/v1/auth/facebook/callback")
    return settings


def _stub_graph(monkeypatch, profile: dict) -> None:
    def fake_get(url: str, params: dict) -> dict:
        if "access_token" in url:
            return {"access_token": "fb-token", "token_type": "bearer"}
        assert params["fields"].startswith("id")
        return profile

    monkeypatch.setattr(facebook_service, "_get", fake_get)


def test_the_button_only_exists_when_the_server_is_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "facebook_app_id", "")
    assert client.get("/api/v1/auth/facebook/status").json() == {"configured": False}
    response = client.get("/api/v1/auth/facebook/start")
    assert response.status_code == 403


def test_start_returns_an_address_with_pkce_and_a_single_use_state(client, facebook):
    response = client.get("/api/v1/auth/facebook/start")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["authorize_url"].startswith("https://www.facebook.com/")
    assert "code_challenge=" in body["authorize_url"]
    assert "code_challenge_method=S256" in body["authorize_url"]
    assert "client_secret" not in body["authorize_url"]
    assert body["state"]


def test_a_callback_with_an_unknown_state_is_refused(client, facebook, monkeypatch):
    _stub_graph(monkeypatch, {"id": "1", "name": "Nobody", "email": "nobody@example.com"})
    response = client.post(
        "/api/v1/auth/facebook/callback", json={"code": "abc", "state": "made-up-state"}
    )
    assert response.status_code == 422


def test_a_new_person_gets_an_account_they_never_set_a_password_for(client, facebook, monkeypatch, db):
    start = client.get("/api/v1/auth/facebook/start").json()
    _stub_graph(monkeypatch, {"id": "fb-77", "name": "Yara Fouad", "email": "Yara@Example.com"})

    response = client.post(
        "/api/v1/auth/facebook/callback", json={"code": "abc", "state": start["state"]}
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["access_token"]
    assert body["user"]["email"] == "yara@example.com"
    row = db.scalar(select(User).where(User.email == "yara@example.com"))
    assert row is not None
    assert row.email_verified_at is not None
    assert row.password_hash == "!"
    link = db.scalar(select(OAuthAccount).where(OAuthAccount.user_id == row.id))
    assert link is not None and link.provider_user_id == "fb-77"


def test_the_same_state_cannot_be_used_twice(client, facebook, monkeypatch):
    start = client.get("/api/v1/auth/facebook/start").json()
    _stub_graph(monkeypatch, {"id": "fb-88", "name": "Two Times", "email": "twice@example.com"})
    first = client.post("/api/v1/auth/facebook/callback", json={"code": "abc", "state": start["state"]})
    assert first.status_code == 200
    second = client.post("/api/v1/auth/facebook/callback", json={"code": "abc", "state": start["state"]})
    assert second.status_code == 422


def test_an_existing_password_account_is_linked_not_duplicated(client, facebook, monkeypatch, db):
    account = register_user(client, email="mona@example.com", username="mona")
    start = client.get("/api/v1/auth/facebook/start").json()
    _stub_graph(monkeypatch, {"id": "fb-99", "name": "Mona", "email": "mona@example.com"})

    response = client.post(
        "/api/v1/auth/facebook/callback", json={"code": "abc", "state": start["state"]}
    )

    assert response.status_code == 200, response.text
    assert response.json()["user"]["id"] == account["user"]["id"]
    users = db.scalars(select(User).where(User.email == "mona@example.com")).all()
    assert len(users) == 1
    assert db.scalar(select(OAuthAccount).where(OAuthAccount.user_id == account["user"]["id"]))


def test_without_a_verified_email_nothing_is_created(client, facebook, monkeypatch, db):
    start = client.get("/api/v1/auth/facebook/start").json()
    _stub_graph(monkeypatch, {"id": "fb-100", "name": "No Mail"})

    response = client.post(
        "/api/v1/auth/facebook/callback", json={"code": "abc", "state": start["state"]}
    )

    assert response.status_code == 422
    assert "email" in response.json()["error"]["message"].lower()
    assert db.scalar(select(OAuthAccount).where(OAuthAccount.provider_user_id == "fb-100")) is None


def _signed(payload: dict, secret: str = "app-secret") -> str:
    raw = json.dumps(payload).encode()
    body = base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
    signature = hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()
    return f"{base64.urlsafe_b64encode(signature).rstrip(b'=').decode()}.{body}"


def test_data_deletion_anonymises_the_account(client, facebook, monkeypatch, db):
    start = client.get("/api/v1/auth/facebook/start").json()
    _stub_graph(monkeypatch, {"id": "fb-123", "name": "Delete Me", "email": "delete@example.com"})
    client.post("/api/v1/auth/facebook/callback", json={"code": "abc", "state": start["state"]})
    row = db.scalar(select(User).where(User.email == "delete@example.com"))
    assert row is not None

    response = client.post(
        "/api/v1/auth/facebook/data-deletion", json={"signed_request": _signed({"user_id": "fb-123"})}
    )

    assert response.status_code == 200, response.text
    assert response.json()["confirmation_code"]
    db.refresh(row)
    assert row.email.endswith("@deleted.bsocial.invalid")
    assert db.scalar(select(OAuthAccount).where(OAuthAccount.provider_user_id == "fb-123")) is None


def test_data_deletion_refuses_a_forged_signature(client, facebook):
    response = client.post(
        "/api/v1/auth/facebook/data-deletion",
        json={"signed_request": _signed({"user_id": "fb-123"}, secret="not-the-secret")},
    )
    assert response.status_code == 422


def test_unlinking_needs_another_way_in(client, facebook, monkeypatch, db):
    start = client.get("/api/v1/auth/facebook/start").json()
    _stub_graph(monkeypatch, {"id": "fb-456", "name": "Only Facebook", "email": "only@example.com"})
    login = client.post("/api/v1/auth/facebook/callback", json={"code": "abc", "state": start["state"]})
    token = login.json()["access_token"]

    response = client.delete("/api/v1/me/linked-accounts/facebook", headers=auth_headers(token))

    assert response.status_code == 409
    assert "password" in response.json()["error"]["message"].lower()


def test_the_callback_follows_the_site_address_not_a_hard_coded_host(monkeypatch):
    """The same image has to work on localhost and on the real host."""
    monkeypatch.setattr(settings, "facebook_app_id", "app-id")
    monkeypatch.setattr(settings, "facebook_app_secret", "app-secret")
    monkeypatch.setattr(settings, "facebook_redirect_uri", "")
    monkeypatch.setattr(settings, "app_base_url", "https://bsocial.ddns.net")
    assert settings.facebook_callback_url == "https://bsocial.ddns.net/auth/facebook/callback"
    assert facebook_service.configured() is True


def test_an_explicit_redirect_still_wins(monkeypatch):
    monkeypatch.setattr(settings, "facebook_redirect_uri", "https://fixed.example/auth/facebook/callback")
    monkeypatch.setattr(settings, "app_base_url", "https://bsocial.ddns.net")
    assert settings.facebook_callback_url == "https://fixed.example/auth/facebook/callback"


def test_the_authorize_url_carries_the_derived_callback(client, monkeypatch):
    monkeypatch.setattr(settings, "facebook_app_id", "app-id")
    monkeypatch.setattr(settings, "facebook_app_secret", "app-secret")
    monkeypatch.setattr(settings, "facebook_redirect_uri", "")
    monkeypatch.setattr(settings, "app_base_url", "https://bsocial.ddns.net")
    body = client.get("/api/v1/auth/facebook/start").json()
    assert "redirect_uri=https%3A%2F%2Fbsocial.ddns.net%2Fauth%2Ffacebook%2Fcallback" in body["authorize_url"]
    assert "app-id" in body["authorize_url"]
    assert "app-secret" not in body["authorize_url"]


def test_a_missing_secret_keeps_the_button_off(monkeypatch):
    monkeypatch.setattr(settings, "facebook_app_id", "app-id")
    monkeypatch.setattr(settings, "facebook_app_secret", "")
    monkeypatch.setattr(settings, "facebook_redirect_uri", "")
    monkeypatch.setattr(settings, "app_base_url", "https://bsocial.ddns.net")
    assert facebook_service.configured() is False
