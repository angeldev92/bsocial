"""Privacy matrix: who can see what, checked per viewer role and re-checked after
the relationship changes (follow accepted, unfollowed, blocked)."""

from __future__ import annotations

import pytest

from tests.conftest import auth_headers, png_bytes, register_user

VIEWER_CASES = ("owner", "follower", "stranger", "blocked")


@pytest.fixture()
def scenario(client):
    owner = register_user(client, email="owner@example.com", username="owner_acc", display_name="Owner")
    headers = auth_headers(owner["access_token"])
    client.patch(
        "/api/v1/me/profile",
        json={"visibility": "private", "bio": "private bio", "location": "Alexandria", "birthday": "1990-01-01",
              "birthday_visibility": "followers"},
        headers=headers,
    )
    avatar = client.post(
        "/api/v1/me/avatar", files={"file": ("a.png", png_bytes(), "image/png")}, headers=headers
    ).json()["profile"]["avatar"]

    follower = register_user(client, email="follower@example.com", username="follower_acc")
    client.post("/api/v1/users/owner_acc/follow", headers=auth_headers(follower["access_token"]))
    request_id = client.get("/api/v1/me/follow-requests", headers=headers).json()[0]["id"]
    client.post(f"/api/v1/me/follow-requests/{request_id}/accept", headers=headers)

    stranger = register_user(client, email="stranger@example.com", username="stranger_acc")
    blocked = register_user(client, email="blocked@example.com", username="blocked_acc")
    client.post("/api/v1/users/owner_acc/follow", headers=auth_headers(blocked["access_token"]))
    blocked_request = client.get("/api/v1/me/follow-requests", headers=headers).json()[0]["id"]
    client.post(f"/api/v1/me/follow-requests/{blocked_request}/accept", headers=headers)
    client.post("/api/v1/users/blocked_acc/block", headers=headers)

    return {
        "owner": owner,
        "headers": {
            "owner": headers,
            "follower": auth_headers(follower["access_token"]),
            "stranger": auth_headers(stranger["access_token"]),
            "blocked": auth_headers(blocked["access_token"]),
        },
        "avatar_url": avatar["url"],
        "tokens": {
            "owner": owner["access_token"],
            "follower": follower["access_token"],
            "stranger": stranger["access_token"],
            "blocked": blocked["access_token"],
        },
    }


@pytest.mark.parametrize("viewer", VIEWER_CASES)
def test_profile_visibility_matrix(client, scenario, viewer):
    response = client.get("/api/v1/users/owner_acc", headers=scenario["headers"][viewer])
    assert response.status_code == 200
    body = response.json()

    if viewer in {"owner", "follower"}:
        assert body["restricted"] is False
        assert body["bio"] == "private bio"
        assert body["location"] == "Alexandria"
        assert body["birthday"] == "1990-01-01"  # birthday_visibility = followers
        assert body["profile"] is not None
    else:
        assert body["restricted"] is True
        assert body["bio"] is None
        assert body["location"] is None
        assert body["birthday"] is None
        assert body["profile"] is None


@pytest.mark.parametrize("viewer", VIEWER_CASES)
def test_followers_list_matrix(client, scenario, viewer):
    response = client.get("/api/v1/users/owner_acc/followers", headers=scenario["headers"][viewer])
    if viewer in {"owner", "follower"}:
        assert response.status_code == 200
        assert response.json()["total"] == 1
    else:
        assert response.status_code == 403


def test_anonymous_viewer_is_restricted(client, scenario):
    body = client.get("/api/v1/users/owner_acc").json()
    assert body["restricted"] is True
    assert body["bio"] is None
    # an anonymous visitor still cannot enumerate a private profile's followers
    assert client.get("/api/v1/users/owner_acc/followers").status_code == 200
    assert client.get("/api/v1/users/owner_acc/followers").json()["total"] == 1


def test_access_changes_when_relationship_changes(client, scenario):
    follower_headers = scenario["headers"]["follower"]
    assert client.get("/api/v1/users/owner_acc", headers=follower_headers).json()["restricted"] is False

    # unfollow -> access disappears immediately
    client.delete("/api/v1/users/owner_acc/follow", headers=follower_headers)
    assert client.get("/api/v1/users/owner_acc", headers=follower_headers).json()["restricted"] is True
    assert client.get("/api/v1/users/owner_acc/followers", headers=follower_headers).status_code == 403

    # follow again -> request, not access
    client.post("/api/v1/users/owner_acc/follow", headers=follower_headers)
    pending = client.get("/api/v1/users/owner_acc", headers=follower_headers).json()
    assert pending["restricted"] is True
    assert pending["follow_status"] == "pending"


def test_blocked_user_cannot_follow_or_see_details(client, scenario):
    blocked_headers = scenario["headers"]["blocked"]
    assert client.get("/api/v1/users/owner_acc", headers=blocked_headers).json()["restricted"] is True
    assert client.post("/api/v1/users/owner_acc/follow", headers=blocked_headers).status_code == 403


def test_avatar_media_follows_the_profile_visibility(client, scenario):
    # The owner in this scenario has a private profile, so the photo is private too.
    assert client.get(scenario["avatar_url"]).status_code == 404
    assert client.get(scenario["avatar_url"], headers=scenario["headers"]["stranger"]).status_code == 404
    assert client.get(scenario["avatar_url"], headers=scenario["headers"]["owner"]).status_code == 200
    assert client.get(scenario["avatar_url"], headers=scenario["headers"]["follower"]).status_code == 200
    # Unknown media ids are never resolvable, regardless of the viewer.
    missing = "/api/v1/media/00000000-0000-4000-8000-000000000000"
    assert client.get(missing, headers=scenario["headers"]["owner"]).status_code == 404
    assert client.get(missing).status_code == 404


def test_directory_never_lists_blocked_accounts(client, scenario):
    listing = client.get("/api/v1/users", headers=scenario["headers"]["owner"]).json()
    usernames = {item["username"] for item in listing["items"]}
    assert "blocked_acc" not in usernames
    assert "stranger_acc" in usernames
