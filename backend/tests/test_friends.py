"""Friend requests, friend lists and the privacy rules around them."""

from __future__ import annotations

from tests.conftest import auth_headers, register_user


def _send(client, account, username: str):
    return client.post(
        "/api/v1/friends/requests", json={"username": username}, headers=auth_headers(account["access_token"])
    )


def _friends(client, account) -> list[dict]:
    return client.get("/api/v1/friends", headers=auth_headers(account["access_token"])).json()["items"]


def _requests(client, account) -> dict:
    return client.get("/api/v1/friends/requests", headers=auth_headers(account["access_token"])).json()


def test_request_then_accept_makes_both_sides_friends(client, user, second_user):
    created = _send(client, user, second_user["user"]["username"])
    assert created.status_code == 201, created.text
    request_id = created.json()["id"]

    incoming = _requests(client, second_user)["incoming"]
    assert [item["id"] for item in incoming] == [request_id]
    assert incoming[0]["user"]["username"] == user["user"]["username"]

    accepted = client.post(
        f"/api/v1/friends/requests/{request_id}/accept", headers=auth_headers(second_user["access_token"])
    )
    assert accepted.status_code == 200

    assert [item["username"] for item in _friends(client, user)] == [second_user["user"]["username"]]
    assert [item["username"] for item in _friends(client, second_user)] == [user["user"]["username"]]


def test_decline_leaves_no_friendship(client, user, second_user):
    request_id = _send(client, user, second_user["user"]["username"]).json()["id"]
    declined = client.post(
        f"/api/v1/friends/requests/{request_id}/decline", headers=auth_headers(second_user["access_token"])
    )
    assert declined.status_code == 200
    assert _friends(client, user) == []
    assert _friends(client, second_user) == []


def test_second_request_from_the_other_side_accepts_the_first(client, user, second_user):
    _send(client, user, second_user["user"]["username"])
    mutual = _send(client, second_user, user["user"]["username"])
    assert mutual.status_code == 201, mutual.text
    assert [item["username"] for item in _friends(client, user)] == [second_user["user"]["username"]]


def test_duplicate_request_is_a_conflict(client, user, second_user):
    assert _send(client, user, second_user["user"]["username"]).status_code == 201
    assert _send(client, user, second_user["user"]["username"]).status_code == 409


def test_cannot_friend_yourself(client, user):
    response = _send(client, user, user["user"]["username"])
    assert response.status_code == 422


def test_unknown_account_is_404(client, user):
    assert _send(client, user, "nobody-here-at-all").status_code == 404


def test_only_the_addressee_can_answer_a_request(client, user, second_user):
    request_id = _send(client, user, second_user["user"]["username"]).json()["id"]
    stranger = register_user(client, display_name="Stranger")
    response = client.post(
        f"/api/v1/friends/requests/{request_id}/accept", headers=auth_headers(stranger["access_token"])
    )
    assert response.status_code == 404
    # Not even the requester can accept on the other side's behalf.
    own = client.post(
        f"/api/v1/friends/requests/{request_id}/accept", headers=auth_headers(user["access_token"])
    )
    assert own.status_code == 404


def test_blocked_account_cannot_send_a_request(client, user, second_user):
    blocked = client.post(
        f"/api/v1/users/{second_user['user']['username']}/block", headers=auth_headers(user["access_token"])
    )
    assert blocked.status_code == 200
    assert _send(client, user, second_user["user"]["username"]).status_code == 404


def test_unfriend_removes_both_directions(client, user, second_user):
    request_id = _send(client, user, second_user["user"]["username"]).json()["id"]
    client.post(f"/api/v1/friends/requests/{request_id}/accept", headers=auth_headers(second_user["access_token"]))
    removed = client.delete(
        f"/api/v1/friends/{second_user['user']['username']}", headers=auth_headers(user["access_token"])
    )
    assert removed.status_code == 200
    assert _friends(client, user) == []
    assert _friends(client, second_user) == []
    # Unfriending twice is a 404, not a silent success.
    again = client.delete(
        f"/api/v1/friends/{second_user['user']['username']}", headers=auth_headers(user["access_token"])
    )
    assert again.status_code == 404


def test_private_account_hides_its_friend_list(client, db, user, second_user):
    request_id = _send(client, user, second_user["user"]["username"]).json()["id"]
    client.post(f"/api/v1/friends/requests/{request_id}/accept", headers=auth_headers(second_user["access_token"]))
    client.patch(
        "/api/v1/me/profile", json={"visibility": "private"}, headers=auth_headers(user["access_token"])
    )

    stranger = register_user(client, display_name="Stranger")
    response = client.get(
        f"/api/v1/friends/{user['user']['username']}", headers=auth_headers(stranger["access_token"])
    )
    assert response.json().get("items") == [], response.text

    # The friend still sees the list, and so does the owner.
    as_friend = client.get(
        f"/api/v1/friends/{user['user']['username']}", headers=auth_headers(second_user["access_token"])
    )
    assert [item["username"] for item in as_friend.json()["items"]] == [second_user["user"]["username"]]
    as_owner = client.get(
        f"/api/v1/friends/{user['user']['username']}", headers=auth_headers(user["access_token"])
    )
    assert as_owner.json()["total"] == 1


def test_friend_endpoints_require_authentication(client, user):
    assert client.get("/api/v1/friends").status_code == 401
    assert client.get("/api/v1/friends/requests").status_code == 401
    assert client.post("/api/v1/friends/requests", json={"username": "x"}).status_code == 401


def test_profile_reports_friend_state_and_count(client, user, second_user):
    request_id = _send(client, user, second_user["user"]["username"]).json()["id"]

    as_requester = client.get(
        f"/api/v1/users/{second_user['user']['username']}", headers=auth_headers(user["access_token"])
    ).json()
    assert as_requester["friend_status"] == "request_sent"

    as_addressee = client.get(
        f"/api/v1/users/{user['user']['username']}", headers=auth_headers(second_user["access_token"])
    ).json()
    assert as_addressee["friend_status"] == "request_received"

    client.post(f"/api/v1/friends/requests/{request_id}/accept", headers=auth_headers(second_user["access_token"]))
    after = client.get(
        f"/api/v1/users/{second_user['user']['username']}", headers=auth_headers(user["access_token"])
    ).json()
    assert after["friend_status"] == "friends"
    assert after["friends_count"] == 1
