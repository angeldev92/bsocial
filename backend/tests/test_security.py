"""Security boundaries: headers, tokens, rate limits, validation and data exposure."""

from __future__ import annotations

import uuid

from app.core.config import settings
from tests.conftest import auth_headers, register_user


def test_health_and_readiness(client):
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["service"] == "Bsocial"
    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "ok"


def test_security_headers_present(client):
    response = client.get("/api/v1/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert response.headers["x-request-id"]


def test_request_id_is_echoed(client):
    response = client.get("/api/v1/health", headers={"x-request-id": "abc123"})
    assert response.headers["x-request-id"] == "abc123"


def test_protected_endpoint_requires_token(client):
    response = client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_garbage_token_rejected(client):
    response = client.get("/api/v1/me", headers={"authorization": "Bearer not.a.token"})
    assert response.status_code == 401


def test_token_from_another_secret_rejected(client, user):
    from app.core import security

    original = settings.secret_key
    try:
        settings.secret_key = "another-secret-key-entirely-different-32-chars"
        forged = security.encode_jwt(
            {"sub": user["user"]["id"], "sid": str(uuid.uuid4()), "role": "admin", "typ": "access"},
            ttl_seconds=600,
        )
    finally:
        settings.secret_key = original
    assert client.get("/api/v1/me", headers=auth_headers(forged)).status_code == 401


def test_expired_access_token_rejected(client, user):
    from app.core import security

    expired = security.encode_jwt(
        {"sub": user["user"]["id"], "sid": str(uuid.uuid4()), "role": "user", "typ": "access"},
        ttl_seconds=-10,
    )
    response = client.get("/api/v1/me", headers=auth_headers(expired))
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Token expired"


def test_login_rate_limit_returns_429(client):
    original = settings.rate_limit_login_per_minute
    settings.rate_limit_login_per_minute = 2
    try:
        register_user(client, email="limited@example.com", username="limiteduser")
        for _ in range(2):
            client.post("/api/v1/auth/login", json={"email": "limited@example.com", "password": "Nope123456!"})
        blocked = client.post("/api/v1/auth/login", json={"email": "limited@example.com", "password": "Nope123456!"})
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "rate_limited"
    finally:
        settings.rate_limit_login_per_minute = original


def test_validation_errors_are_structured(client):
    response = client.post("/api/v1/auth/register", json={"email": "not-an-email"})
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert isinstance(body["error"]["details"], list)


def test_response_never_leaks_password_hash(client, user):
    response = client.get("/api/v1/me", headers=auth_headers(user["access_token"]))
    assert "scrypt$" not in response.text
    assert "password_hash" not in response.text


def test_sql_injection_attempt_is_parameterised(client, user):
    payload = "'; DROP TABLE users; --"
    response = client.get(f"/api/v1/users?q={payload}", headers=auth_headers(user["access_token"]))
    assert response.status_code == 200
    assert client.get("/api/v1/health/ready").status_code == 200


def test_unknown_api_route_returns_json_404(client):
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
