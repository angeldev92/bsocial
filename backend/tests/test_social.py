"""Follow graph, privacy and blocking."""

from __future__ import annotations

from tests.conftest import auth_headers, register_user


def test_follow_updates_counts_and_cards(client, user, second_user):
    target = second_user["user"]["username"]
    response = client.post(f"/api/v1/users/{target}/follow", headers=auth_headers(user["access_token"]))
    assert response.status_code == 200
    assert response.json()["message"] == "Following"

    profile = client.get(f"/api/v1/users/{target}", headers=auth_headers(user["access_token"])).json()
    assert profile["followers_count"] == 1
    assert profile["is_following"] is True

    mine = client.get("/api/v1/me", headers=auth_headers(user["access_token"])).json()
    assert mine["username"] == user["user"]["username"]
    following = client.get(
        f"/api/v1/users/{mine['username']}/following", headers=auth_headers(user["access_token"])
    ).json()
    assert following["total"] == 1
    assert following["items"][0]["username"] == target


def test_cannot_follow_self(client, user):
    response = client.post(
        f"/api/v1/users/{user['user']['username']}/follow", headers=auth_headers(user["access_token"])
    )
    assert response.status_code == 422


def test_duplicate_follow_conflicts(client, user, second_user):
    target = second_user["user"]["username"]
    client.post(f"/api/v1/users/{target}/follow", headers=auth_headers(user["access_token"]))
    again = client.post(f"/api/v1/users/{target}/follow", headers=auth_headers(user["access_token"]))
    assert again.status_code == 409


def test_unfollow(client, user, second_user):
    target = second_user["user"]["username"]
    client.post(f"/api/v1/users/{target}/follow", headers=auth_headers(user["access_token"]))
    response = client.delete(f"/api/v1/users/{target}/follow", headers=auth_headers(user["access_token"]))
    assert response.status_code == 200
    profile = client.get(f"/api/v1/users/{target}").json()
    assert profile["followers_count"] == 0


def test_private_profile_requires_approval(client, user, second_user):
    target = second_user["user"]["username"]
    headers = auth_headers(second_user["access_token"])
    client.patch("/api/v1/me/profile", json={"visibility": "private", "bio": "secret bio"}, headers=headers)

    request = client.post(f"/api/v1/users/{target}/follow", headers=auth_headers(user["access_token"]))
    assert request.json()["message"] == "Follow request sent"

    public_view = client.get(f"/api/v1/users/{target}", headers=auth_headers(user["access_token"])).json()
    assert public_view["restricted"] is True
    assert public_view["bio"] is None
    assert public_view["follow_status"] == "pending"

    pending = client.get("/api/v1/me/follow-requests", headers=headers).json()
    assert len(pending) == 1
    accepted = client.post(f"/api/v1/me/follow-requests/{pending[0]['id']}/accept", headers=headers)
    assert accepted.status_code == 200

    after = client.get(f"/api/v1/users/{target}", headers=auth_headers(user["access_token"])).json()
    assert after["restricted"] is False
    assert after["bio"] == "secret bio"
    assert after["follow_status"] == "accepted"


def test_decline_follow_request(client, user, second_user):
    target = second_user["user"]["username"]
    client.patch("/api/v1/me/profile", json={"visibility": "private"}, headers=auth_headers(second_user["access_token"]))
    client.post(f"/api/v1/users/{target}/follow", headers=auth_headers(user["access_token"]))
    pending = client.get("/api/v1/me/follow-requests", headers=auth_headers(second_user["access_token"])).json()
    declined = client.post(
        f"/api/v1/me/follow-requests/{pending[0]['id']}/decline", headers=auth_headers(second_user["access_token"])
    )
    assert declined.status_code == 200
    profile = client.get(f"/api/v1/users/{target}").json()
    assert profile["followers_count"] == 0


def test_block_removes_follow_and_prevents_new_ones(client, user, second_user):
    target = second_user["user"]["username"]
    client.post(f"/api/v1/users/{target}/follow", headers=auth_headers(user["access_token"]))
    blocker = user["user"]["username"]
    blocked = client.post(f"/api/v1/users/{blocker}/block", headers=auth_headers(second_user["access_token"]))
    assert blocked.status_code == 200

    profile = client.get(f"/api/v1/users/{target}", headers=auth_headers(user["access_token"])).json()
    assert profile["is_blocked"] is True
    assert profile["followers_count"] == 0
    assert profile["bio"] is None

    attempt = client.post(f"/api/v1/users/{target}/follow", headers=auth_headers(user["access_token"]))
    assert attempt.status_code == 403

    listing = client.get("/api/v1/me/blocks", headers=auth_headers(second_user["access_token"])).json()
    assert len(listing) == 1
    assert listing[0]["username"] == user["user"]["username"]


def test_unblock(client, user, second_user):
    target = second_user["user"]["username"]
    client.post(f"/api/v1/users/{target}/block", headers=auth_headers(user["access_token"]))
    response = client.delete(f"/api/v1/users/{target}/block", headers=auth_headers(user["access_token"]))
    assert response.status_code == 200
    assert client.post(f"/api/v1/users/{target}/follow", headers=auth_headers(user["access_token"])).status_code == 200


def test_directory_search_and_block_filtering(client, user, second_user):
    listing = client.get("/api/v1/users", headers=auth_headers(user["access_token"])).json()
    usernames = [item["username"] for item in listing["items"]]
    assert second_user["user"]["username"] in usernames
    assert user["user"]["username"] not in usernames

    search = client.get(
        f"/api/v1/users?q={second_user['user']['username']}", headers=auth_headers(user["access_token"])
    ).json()
    assert search["total"] == 1

    client.post(
        f"/api/v1/users/{second_user['user']['username']}/block", headers=auth_headers(user["access_token"])
    )
    after = client.get("/api/v1/users", headers=auth_headers(user["access_token"])).json()
    assert second_user["user"]["username"] not in [item["username"] for item in after["items"]]


def test_unknown_profile_returns_404(client):
    assert client.get("/api/v1/users/nobody-here").status_code == 404
