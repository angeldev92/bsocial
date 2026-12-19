"""Notifications: creation from real events, reading, and the privacy rules."""

from __future__ import annotations

from tests.conftest import auth_headers, register_user


def _feed(client, account) -> dict:
    return client.get("/api/v1/notifications", headers=auth_headers(account["access_token"])).json()


def _post(client, account, **extra) -> dict:
    response = client.post(
        "/api/v1/posts",
        json={"body": "hello", "visibility": "public", **extra},
        headers=auth_headers(account["access_token"]),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_reaction_and_comment_notify_the_author(client, user, second_user):
    post = _post(client, user)
    headers = auth_headers(second_user["access_token"])
    client.put(f"/api/v1/posts/{post['id']}/reaction", json={"kind": "like"}, headers=headers)
    client.post(f"/api/v1/posts/{post['id']}/comments", json={"body": "nice one"}, headers=headers)

    page = _feed(client, user)
    kinds = sorted(item["type"] for item in page["items"])
    assert kinds == ["comment", "reaction"]
    assert page["unread"] == 2
    assert all(item["actor"]["username"] == second_user["user"]["username"] for item in page["items"])
    comment = next(item for item in page["items"] if item["type"] == "comment")
    assert comment["payload"]["excerpt"] == "nice one"
    # The post id travels with the notification so the reader can open the post itself.
    assert comment["payload"]["post_id"] == post["id"]


def test_reply_notifies_the_parent_author(client, user, second_user):
    post = _post(client, user)
    headers = auth_headers(second_user["access_token"])
    parent = client.post(f"/api/v1/posts/{post['id']}/comments", json={"body": "root"}, headers=headers).json()

    third = register_user(client, display_name="Third Person")
    reply = client.post(
        f"/api/v1/posts/{post['id']}/comments",
        json={"body": "answer", "parent_id": parent["id"]},
        headers=auth_headers(third["access_token"]),
    )
    assert reply.status_code == 201

    feed = _feed(client, second_user)
    kinds = [item["type"] for item in feed["items"]]
    assert "reply" in kinds
    reply_item = next(item for item in feed["items"] if item["type"] == "reply")
    assert reply_item["payload"]["post_id"] == post["id"]


def test_your_own_actions_never_notify_you(client, user):
    post = _post(client, user)
    client.put(f"/api/v1/posts/{post['id']}/reaction", json={"kind": "like"}, headers=auth_headers(user["access_token"]))
    client.post(
        f"/api/v1/posts/{post['id']}/comments", json={"body": "self"}, headers=auth_headers(user["access_token"])
    )
    assert _feed(client, user)["items"] == []


def test_follow_and_friend_events_notify(client, user, second_user):
    client.post(f"/api/v1/users/{second_user['user']['username']}/follow", headers=auth_headers(user["access_token"]))
    request_id = client.post(
        "/api/v1/friends/requests",
        json={"username": second_user["user"]["username"]},
        headers=auth_headers(user["access_token"]),
    ).json()["id"]

    kinds = [item["type"] for item in _feed(client, second_user)["items"]]
    assert "follow" in kinds
    assert "friend_request" in kinds

    client.post(f"/api/v1/friends/requests/{request_id}/accept", headers=auth_headers(second_user["access_token"]))
    kinds_after = [item["type"] for item in _feed(client, user)["items"]]
    assert "friend_accepted" in kinds_after


def test_blocked_account_cannot_notify(client, user, second_user):
    post = _post(client, user)
    client.post(f"/api/v1/users/{second_user['user']['username']}/block", headers=auth_headers(user["access_token"]))
    # The blocked account cannot react or comment on the blocker's post at all.
    headers = auth_headers(second_user["access_token"])
    assert client.put(f"/api/v1/posts/{post['id']}/reaction", json={"kind": "like"}, headers=headers).status_code == 404
    assert _feed(client, user)["items"] == []


def test_mark_read_and_read_all(client, user, second_user):
    post = _post(client, user)
    headers = auth_headers(second_user["access_token"])
    client.put(f"/api/v1/posts/{post['id']}/reaction", json={"kind": "like"}, headers=headers)
    client.post(f"/api/v1/posts/{post['id']}/comments", json={"body": "yo"}, headers=headers)

    page = _feed(client, user)
    first = page["items"][0]["id"]
    read = client.post(f"/api/v1/notifications/{first}/read", headers=auth_headers(user["access_token"]))
    assert read.status_code == 200
    assert read.json()["read_at"] is not None
    assert _feed(client, user)["unread"] == 1

    client.post("/api/v1/notifications/read-all", headers=auth_headers(user["access_token"]))
    after = _feed(client, user)
    assert after["unread"] == 0
    assert all(item["read_at"] is not None for item in after["items"])


def test_unread_count_and_unread_filter(client, user, second_user):
    post = _post(client, user)
    client.put(
        f"/api/v1/posts/{post['id']}/reaction",
        json={"kind": "like"},
        headers=auth_headers(second_user["access_token"]),
    )
    count = client.get("/api/v1/notifications/unread-count", headers=auth_headers(user["access_token"]))
    assert count.json() == {"unread": 1}
    unread = client.get("/api/v1/notifications?unread=true", headers=auth_headers(user["access_token"])).json()
    assert len(unread["items"]) == 1
    client.post("/api/v1/notifications/read-all", headers=auth_headers(user["access_token"]))
    empty = client.get("/api/v1/notifications?unread=true", headers=auth_headers(user["access_token"])).json()
    assert empty["items"] == []


def test_notifications_are_private_to_the_recipient(client, user, second_user):
    post = _post(client, user)
    client.put(
        f"/api/v1/posts/{post['id']}/reaction",
        json={"kind": "like"},
        headers=auth_headers(second_user["access_token"]),
    )
    notification_id = _feed(client, user)["items"][0]["id"]
    response = client.post(
        f"/api/v1/notifications/{notification_id}/read", headers=auth_headers(second_user["access_token"])
    )
    assert response.status_code == 404
    assert _feed(client, second_user)["items"] == []


def test_preferences_can_turn_a_type_off(client, user, second_user):
    response = client.patch(
        "/api/v1/notifications/preferences/reaction",
        json={"in_app": False},
        headers=auth_headers(user["access_token"]),
    )
    assert response.status_code == 200
    assert response.json()["in_app"] is False

    post = _post(client, user)
    client.put(
        f"/api/v1/posts/{post['id']}/reaction",
        json={"kind": "like"},
        headers=auth_headers(second_user["access_token"]),
    )
    assert _feed(client, user)["items"] == []

    prefs = client.get("/api/v1/notifications/preferences", headers=auth_headers(user["access_token"])).json()
    reaction = next(item for item in prefs if item["type"] == "reaction")
    assert reaction == {"type": "reaction", "in_app": False, "email": False}
    # Other types stay on by default.
    assert next(item for item in prefs if item["type"] == "comment")["in_app"] is True


def test_notification_endpoints_require_authentication(client):
    assert client.get("/api/v1/notifications").status_code == 401
    assert client.get("/api/v1/notifications/unread-count").status_code == 401
    assert client.get("/api/v1/notifications/preferences").status_code == 401
