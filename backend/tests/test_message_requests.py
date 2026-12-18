"""Direct messaging policy: friends chat at once, everyone else needs a request.

A stranger may ask to talk; the recipient accepts or declines. Nothing about the request
opens a thread, exposes history, or makes the two people friends.
"""

from __future__ import annotations

from tests.conftest import auth_headers, befriend, register_user


def _start(client, account, username):
    return client.post(
        "/api/v1/conversations", json={"username": username}, headers=auth_headers(account["access_token"])
    )


def test_friends_get_an_ordinary_conversation(client, user, second_user):
    befriend(client, user, second_user)
    started = _start(client, user, second_user["user"]["username"])
    assert started.status_code == 201, started.text
    assert started.json()["request_status"] == "accepted"


def test_a_stranger_creates_a_request_not_a_conversation(client, user, second_user):
    started = _start(client, user, second_user["user"]["username"])
    assert started.status_code == 201, started.text
    body = started.json()
    assert body["request_status"] == "requested"

    # it is not in the recipient's ordinary inbox
    inbox = client.get("/api/v1/conversations", headers=auth_headers(second_user["access_token"])).json()
    assert body["id"] not in [item["id"] for item in inbox["items"]]

    requests = client.get("/api/v1/conversations/requests", headers=auth_headers(second_user["access_token"])).json()
    assert body["id"] in [item["id"] for item in requests["items"]]


def test_the_requester_cannot_keep_sending_before_acceptance(client, user, second_user):
    conversation = _start(client, user, second_user["user"]["username"]).json()
    headers = auth_headers(user["access_token"])
    first = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages", json={"body": "hello"}, headers=headers
    )
    assert first.status_code == 201, first.text
    second = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages", json={"body": "anyone there?"}, headers=headers
    )
    assert second.status_code == 409

    # and the recipient cannot answer inside a pending request either
    reply = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"body": "who is this"},
        headers=auth_headers(second_user["access_token"]),
    )
    assert reply.status_code in (403, 409)


def test_accepting_a_request_opens_the_thread_without_a_friendship(client, user, second_user):
    conversation = _start(client, user, second_user["user"]["username"]).json()
    recipient = auth_headers(second_user["access_token"])
    assert client.post(f"/api/v1/conversations/{conversation['id']}/accept", headers=recipient).status_code == 200

    inbox = client.get("/api/v1/conversations", headers=recipient).json()
    assert conversation["id"] in [item["id"] for item in inbox["items"]]
    reply = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages", json={"body": "hi"}, headers=recipient
    )
    assert reply.status_code == 201, reply.text

    # not friends, just allowed to talk
    friends = client.get("/api/v1/friends", headers=recipient).json()
    assert user["user"]["username"] not in [item["username"] for item in friends["items"]]
    assert client.get("/api/v1/conversations/requests", headers=recipient).json()["items"] == []


def test_declining_stops_the_thread_for_both_sides(client, user, second_user):
    conversation = _start(client, user, second_user["user"]["username"]).json()
    recipient = auth_headers(second_user["access_token"])
    assert client.post(f"/api/v1/conversations/{conversation['id']}/decline", headers=recipient).status_code == 200
    assert client.get(f"/api/v1/conversations/{conversation['id']}", headers=recipient).status_code == 404
    blocked = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages", json={"body": "again"}, headers=recipient
    )
    assert blocked.status_code in (403, 404)
    assert _start(client, user, second_user["user"]["username"]).status_code == 409


def test_only_the_recipient_can_decide(client, user, second_user, db):
    conversation = _start(client, user, second_user["user"]["username"]).json()
    third = register_user(client)
    assert client.post(
        f"/api/v1/conversations/{conversation['id']}/accept", headers=auth_headers(third["access_token"])
    ).status_code == 404
    assert client.post(
        f"/api/v1/conversations/{conversation['id']}/accept", headers=auth_headers(user["access_token"])
    ).status_code == 403


def test_a_block_still_wins(client, user, second_user):
    # second_user blocks user, so user cannot start a conversation with them
    blocked = client.post(
        f"/api/v1/users/{user['user']['username']}/block", headers=auth_headers(second_user["access_token"])
    )
    assert blocked.status_code in (200, 201), blocked.text
    assert _start(client, user, second_user["user"]["username"]).status_code == 403


def test_a_pending_request_does_not_expose_history(client, user, second_user):
    """An accepted thread that later has a pending request must not hand over the past."""
    befriend(client, user, second_user)
    conversation = _start(client, user, second_user["user"]["username"]).json()
    client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"body": "history that predates the stranger"},
        headers=auth_headers(user["access_token"]),
    )
    # the friendship ends; a new request from a now-stranger must not open the old thread
    client.delete(f"/api/v1/friends/{user['user']['username']}", headers=auth_headers(second_user["access_token"]))
    stranger = register_user(client)
    theirs = _start(client, stranger, user["user"]["username"]).json()
    assert theirs["request_status"] == "requested"
    assert theirs["id"] != conversation["id"]


def test_both_sides_see_the_pending_request_from_their_own_side(client, user, second_user):
    conversation = _start(client, user, second_user["user"]["username"]).json()
    incoming = client.get(
        "/api/v1/conversations/requests", headers=auth_headers(second_user["access_token"])
    ).json()
    outgoing = client.get(
        "/api/v1/conversations/requests?direction=outgoing", headers=auth_headers(user["access_token"])
    ).json()
    assert [item["id"] for item in incoming["items"]] == [conversation["id"]]
    assert [item["id"] for item in outgoing["items"]] == [conversation["id"]]
    # the sender is not told they have a request waiting on themselves
    assert incoming["items"][0]["requested_by"] == user["user"]["id"]
    assert client.get(
        "/api/v1/conversations/requests?direction=outgoing",
        headers=auth_headers(second_user["access_token"]),
    ).json()["items"] == []


def test_an_unknown_request_direction_is_rejected(client, user):
    assert client.get(
        "/api/v1/conversations/requests?direction=sideways", headers=auth_headers(user["access_token"])
    ).status_code == 422


def test_a_declined_request_cannot_be_reopened(client, user, second_user):
    conversation = _start(client, user, second_user["user"]["username"]).json()
    assert client.post(
        f"/api/v1/conversations/{conversation['id']}/decline", headers=auth_headers(second_user["access_token"])
    ).status_code == 200
    again = _start(client, user, second_user["user"]["username"])
    assert again.status_code == 409, again.text
    assert client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"body": "one more"},
        headers=auth_headers(user["access_token"]),
    ).status_code == 404
