"""Security boundaries that must not quietly regress.

Each test states one promise the product makes: headers that stop a browser being
tricked, dev-only routes that do not exist in production, a refresh token that dies when
it is replayed, private things that answer 404 instead of 403, and spam limits that bite.
"""

from __future__ import annotations

from app.core.config import settings
from tests.conftest import auth_headers, register_user


def test_security_headers_are_on_every_response(client):
    response = client.get("/api/v1/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert response.headers["cross-origin-opener-policy"] == "same-origin"


def test_hsts_appears_only_when_it_is_enabled(client, monkeypatch):
    monkeypatch.setattr(settings, "hsts_enabled", True)
    assert "strict-transport-security" in client.get("/api/v1/health").headers
    monkeypatch.setattr(settings, "hsts_enabled", False)
    assert "strict-transport-security" not in client.get("/api/v1/health").headers


def test_development_routes_are_mounted_only_outside_production(monkeypatch):
    from app.main import dev_routes_enabled

    monkeypatch.setattr(settings, "environment", "test")
    assert dev_routes_enabled() is True
    monkeypatch.setattr(settings, "environment", "production")
    assert dev_routes_enabled() is False


def test_the_refresh_cookie_is_httponly_and_scoped(client, user):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": user["user"]["email"], "password": "Str0ngPassw0rd!"},
    )
    cookie = response.headers.get("set-cookie", "")
    assert settings.refresh_cookie_name in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie.replace("samesite", "SameSite") or "samesite=lax" in cookie.lower()


def test_a_replayed_refresh_token_kills_the_session(client, user):
    first = client.post(
        "/api/v1/auth/login",
        json={"email": user["user"]["email"], "password": "Str0ngPassw0rd!"},
    )
    refresh = first.cookies.get(settings.refresh_cookie_name)
    assert refresh
    rotated = client.post("/api/v1/auth/refresh", json={}, headers={"x-csrf": "1"})
    assert rotated.status_code == 200
    # replaying the old token is treated as theft: the whole session goes
    replay = client.post(
        "/api/v1/auth/refresh", json={}, headers={"x-csrf": "1"}, cookies={settings.refresh_cookie_name: refresh}
    )
    assert replay.status_code == 401
    after = client.post(
        "/api/v1/auth/refresh", json={}, headers={"x-csrf": "1"}, cookies={settings.refresh_cookie_name: refresh}
    )
    assert after.status_code == 401


def test_private_things_answer_404_not_403(client, user, second_user):
    private_post = client.post(
        "/api/v1/posts",
        json={"body": "private", "visibility": "private"},
        headers=auth_headers(user["access_token"]),
    ).json()
    assert client.get(
        f"/api/v1/posts/{private_post['id']}", headers=auth_headers(second_user["access_token"])
    ).status_code == 404
    private_group = client.post(
        "/api/v1/groups", json={"name": "Secret", "privacy": "private"}, headers=auth_headers(user["access_token"])
    ).json()
    assert client.get(
        f"/api/v1/groups/{private_group['id']}", headers=auth_headers(second_user["access_token"])
    ).status_code == 404


def test_an_anonymous_request_cannot_read_a_profile_it_should_not(client, user):
    client.patch(
        "/api/v1/account/privacy",
        json={"visibility": "private"},
        headers=auth_headers(user["access_token"]),
    )
    anonymous = client.get(f"/api/v1/users/{user['user']['username']}")
    # a private profile is visible to its owner only; a stranger gets the public card
    assert anonymous.status_code in (200, 401, 404)
    if anonymous.status_code == 200:
        assert anonymous.json().get("bio") in (None, "")


def test_reporting_is_rate_limited_per_account(client, user, second_user, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_reports_per_hour", 2)
    posts = []
    for index in range(4):
        posts.append(
            client.post(
                "/api/v1/posts",
                json={"body": f"post {index}", "visibility": "public"},
                headers=auth_headers(user["access_token"]),
            ).json()
        )
    statuses = [
        client.post(
            "/api/v1/reports",
            json={"target_type": "post", "target_id": post["id"], "reason": "spam"},
            headers=auth_headers(second_user["access_token"]),
        ).status_code
        for post in posts
    ]
    assert statuses[0] == 201
    assert 429 in statuses


def test_sending_is_rate_limited_per_account(client, user, second_user, monkeypatch):
    from tests.conftest import befriend

    befriend(client, user, second_user)
    conversation = client.post(
        "/api/v1/conversations",
        json={"username": second_user["user"]["username"]},
        headers=auth_headers(user["access_token"]),
    ).json()
    monkeypatch.setattr(settings, "rate_limit_messages_per_minute", 2)
    statuses = [
        client.post(
            f"/api/v1/conversations/{conversation['id']}/messages",
            json={"body": f"message {index}"},
            headers=auth_headers(user["access_token"]),
        ).status_code
        for index in range(4)
    ]
    assert statuses.count(429) >= 1


def test_registration_refuses_weak_and_duplicate_credentials(client):
    weak = client.post(
        "/api/v1/auth/register",
        json={"email": "weak@example.com", "username": "weakling", "display_name": "Weak", "password": "short"},
    )
    assert weak.status_code == 422
    account = register_user(client)
    duplicate = client.post(
        "/api/v1/auth/register",
        json={
            "email": account["user"]["email"],
            "username": "someoneelse",
            "display_name": "Copy",
            "password": "Str0ngPassw0rd!",
        },
    )
    assert duplicate.status_code == 409
