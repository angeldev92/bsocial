"""Conversations and messages: who may read, write and be notified."""

from __future__ import annotations

from tests.conftest import auth_headers, befriend, png_bytes, register_user


def _direct(client, account, username: str):
    return client.post(
        "/api/v1/conversations", json={"username": username}, headers=auth_headers(account["access_token"])
    )


def _send(client, account, conversation_id: str, body: str = "hello"):
    return client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"body": body},
        headers=auth_headers(account["access_token"]),
    )


def _conversations(client, account) -> dict:
    return client.get("/api/v1/conversations", headers=auth_headers(account["access_token"])).json()


def test_direct_conversation_and_messages(client, user, second_user):
    created = _direct(client, user, second_user["user"]["username"])
    assert created.status_code == 201, created.text
    conversation = created.json()
    assert conversation["kind"] == "direct"
    assert len(conversation["participants"]) == 2

    sent = _send(client, user, conversation["id"], "first message")
    assert sent.status_code == 201, sent.text
    assert sent.json()["is_mine"] is True

    listing = client.get(
        f"/api/v1/conversations/{conversation['id']}/messages",
        headers=auth_headers(second_user["access_token"]),
    ).json()
    assert [item["body"] for item in listing["items"]] == ["first message"]
    assert listing["items"][0]["sender"]["username"] == user["user"]["username"]


def test_starting_a_direct_twice_reuses_the_same_conversation(client, user, second_user):
    first = _direct(client, user, second_user["user"]["username"]).json()
    second = _direct(client, user, second_user["user"]["username"]).json()
    assert first["id"] == second["id"]


def test_unread_count_and_mark_read(client, user, second_user):
    befriend(client, user, second_user)
    conversation = _direct(client, user, second_user["user"]["username"]).json()
    _send(client, user, conversation["id"], "one")
    _send(client, user, conversation["id"], "two")

    inbox = _conversations(client, second_user)
    assert inbox["items"][0]["unread"] == 2

    read = client.post(
        f"/api/v1/conversations/{conversation['id']}/read",
        headers=auth_headers(second_user["access_token"]),
    )
    assert read.status_code == 200
    assert _conversations(client, second_user)["items"][0]["unread"] == 0


def test_outsider_cannot_read_or_write_a_conversation(client, user, second_user):
    conversation = _direct(client, user, second_user["user"]["username"]).json()
    _send(client, user, conversation["id"], "private words")

    stranger = register_user(client, display_name="Stranger")
    headers = auth_headers(stranger["access_token"])
    assert client.get(f"/api/v1/conversations/{conversation['id']}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/conversations/{conversation['id']}/messages", headers=headers).status_code == 404
    assert (
        client.post(
            f"/api/v1/conversations/{conversation['id']}/messages", json={"body": "hi"}, headers=headers
        ).status_code
        == 404
    )
    assert _conversations(client, stranger)["items"] == []


def test_blocked_account_cannot_message(client, user, second_user):
    conversation = _direct(client, user, second_user["user"]["username"]).json()
    client.post(f"/api/v1/users/{second_user['user']['username']}/block", headers=auth_headers(user["access_token"]))
    response = _send(client, second_user, conversation["id"], "let me in")
    assert response.status_code == 403


def test_cannot_start_a_conversation_with_yourself(client, user):
    assert _direct(client, user, user["user"]["username"]).status_code == 422


def test_group_conversation_reaches_every_member(client, user, second_user):
    third = register_user(client, display_name="Third Person")
    created = client.post(
        "/api/v1/conversations/groups",
        json={"title": "Weekend plan", "usernames": [second_user["user"]["username"], third["user"]["username"]]},
        headers=auth_headers(user["access_token"]),
    )
    assert created.status_code == 201, created.text
    conversation = created.json()
    assert conversation["kind"] == "group"
    assert conversation["title"] == "Weekend plan"
    assert len(conversation["participants"]) == 3

    _send(client, user, conversation["id"], "who is in?")
    inbox = _conversations(client, third)
    assert inbox["items"][0]["unread"] == 1


def test_group_rejects_unknown_members(client, user):
    response = client.post(
        "/api/v1/conversations/groups",
        json={"title": "Ghosts", "usernames": ["nobody-here"]},
        headers=auth_headers(user["access_token"]),
    )
    assert response.status_code == 422


def test_message_needs_text_or_media(client, user, second_user):
    conversation = _direct(client, user, second_user["user"]["username"]).json()
    assert _send(client, user, conversation["id"], "   ").status_code == 422


def test_message_media_must_be_yours(client, user, second_user):
    conversation = _direct(client, user, second_user["user"]["username"]).json()
    upload = client.post(
        "/api/v1/media/attachments",
        files={"file": ("a.png", png_bytes(), "image/png")},
        headers=auth_headers(second_user["access_token"]),
    )
    media_id = upload.json()["id"]
    response = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"body": "look", "media_id": media_id},
        headers=auth_headers(user["access_token"]),
    )
    assert response.status_code == 422


def test_own_message_with_media_is_delivered(client, user, second_user):
    conversation = _direct(client, user, second_user["user"]["username"]).json()
    upload = client.post(
        "/api/v1/media/attachments",
        files={"file": ("a.png", png_bytes(), "image/png")},
        headers=auth_headers(user["access_token"]),
    )
    media_id = upload.json()["id"]
    response = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"body": "photo", "media_id": media_id},
        headers=auth_headers(user["access_token"]),
    )
    assert response.status_code == 201, response.text
    assert response.json()["media"]["id"] == media_id


def test_only_the_sender_can_delete_a_message(client, user, second_user):
    conversation = _direct(client, user, second_user["user"]["username"]).json()
    message = _send(client, user, conversation["id"], "regret").json()

    denied = client.delete(
        f"/api/v1/conversations/{conversation['id']}/messages/{message['id']}",
        headers=auth_headers(second_user["access_token"]),
    )
    assert denied.status_code == 404

    removed = client.delete(
        f"/api/v1/conversations/{conversation['id']}/messages/{message['id']}",
        headers=auth_headers(user["access_token"]),
    )
    assert removed.status_code == 200
    listing = client.get(
        f"/api/v1/conversations/{conversation['id']}/messages",
        headers=auth_headers(user["access_token"]),
    ).json()
    assert listing["items"] == []


def test_new_message_notifies_the_other_participant(client, user, second_user):
    conversation = _direct(client, user, second_user["user"]["username"]).json()
    _send(client, user, conversation["id"], "ping")
    notifications = client.get(
        "/api/v1/notifications", headers=auth_headers(second_user["access_token"])
    ).json()
    assert any(item["type"] == "message" for item in notifications["items"])


def test_conversations_require_authentication(client):
    assert client.get("/api/v1/conversations").status_code == 401
    assert client.post("/api/v1/conversations", json={"username": "x"}).status_code == 401


def test_a_message_can_be_a_sticker(client, user, second_user):
    from tests.conftest import befriend

    befriend(client, user, second_user)
    conversation = client.post(
        "/api/v1/conversations",
        json={"username": user["user"]["username"]},
        headers=auth_headers(second_user["access_token"]),
    ).json()

    from app.services import stickers

    sticker = stickers.items()[0]["id"]
    sent = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"sticker_id": sticker},
        headers=auth_headers(second_user["access_token"]),
    )
    assert sent.status_code == 201, sent.text
    assert sent.json()["sticker_id"] == sticker
    assert sent.json()["body"] == ""


def test_a_sticker_that_is_not_in_the_catalogue_is_refused(client, user, second_user):
    from tests.conftest import befriend

    befriend(client, user, second_user)
    conversation = client.post(
        "/api/v1/conversations",
        json={"username": user["user"]["username"]},
        headers=auth_headers(second_user["access_token"]),
    ).json()
    refused = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"sticker_id": "not-a-real-sticker"},
        headers=auth_headers(second_user["access_token"]),
    )
    assert refused.status_code == 422, refused.text


def test_an_empty_message_is_still_refused(client, user, second_user):
    from tests.conftest import befriend

    befriend(client, user, second_user)
    conversation = client.post(
        "/api/v1/conversations",
        json={"username": user["user"]["username"]},
        headers=auth_headers(second_user["access_token"]),
    ).json()
    refused = client.post(
        f"/api/v1/conversations/{conversation['id']}/messages",
        json={"body": "   "},
        headers=auth_headers(second_user["access_token"]),
    )
    assert refused.status_code == 422, refused.text


def _reply_conversation(client, a, b) -> dict:
    response = client.post(
        "/api/v1/conversations", json={"username": b["user"]["username"]}, headers=auth_headers(a["access_token"])
    )
    assert response.status_code in (200, 201), response.text
    return response.json()


def _reply_send(client, account, conversation_id, **body):
    return client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"body": "hello", **body},
        headers=auth_headers(account["access_token"]),
    )


def test_a_message_can_answer_an_earlier_one(client, user, second_user):
    conversation = _reply_conversation(client, user, second_user)
    first = _reply_send(client, user, conversation["id"]).json()
    # The first message is a request; the recipient accepts it before answering.
    accepted = client.post(
        f"/api/v1/conversations/{conversation['id']}/accept", headers=auth_headers(second_user["access_token"])
    )
    assert accepted.status_code == 200, accepted.text
    reply = _reply_send(client, second_user, conversation["id"], body="answering you", reply_to_id=first["id"])
    assert reply.status_code == 201, reply.text
    quoted = reply.json()["reply_to"]
    assert quoted["id"] == first["id"]
    assert quoted["sender_username"] == user["user"]["username"]
    assert quoted["excerpt"] == "hello"

    # The quote survives a reload of the thread.
    listed = client.get(
        f"/api/v1/conversations/{conversation['id']}/messages", headers=auth_headers(user["access_token"])
    ).json()
    mine = next(item for item in listed["items"] if item["id"] == reply.json()["id"])
    assert mine["reply_to"]["id"] == first["id"]


def test_a_reply_cannot_quote_a_message_from_another_conversation(client, user, second_user):
    third = register_user(client, display_name="Third Person")
    ours = _reply_conversation(client, user, second_user)
    theirs = _reply_conversation(client, user, third)
    client.post(f"/api/v1/conversations/{theirs['id']}/accept", headers=auth_headers(third["access_token"]))
    secret = _reply_send(client, third, theirs["id"], body="not for you").json()
    assert "id" in secret, secret

    client.post(f"/api/v1/conversations/{ours['id']}/accept", headers=auth_headers(second_user["access_token"]))
    refused = _reply_send(client, second_user, ours["id"], reply_to_id=secret["id"])
    assert refused.status_code == 422, refused.text
    assert "in this conversation" in refused.text


def test_a_reply_to_a_deleted_message_is_refused(client, user, second_user):
    conversation = _reply_conversation(client, user, second_user)
    first = _reply_send(client, user, conversation["id"]).json()
    deleted = client.delete(
        f"/api/v1/conversations/{conversation['id']}/messages/{first['id']}",
        headers=auth_headers(user["access_token"]),
    )
    assert deleted.status_code == 200, deleted.text
    client.post(f"/api/v1/conversations/{conversation['id']}/accept", headers=auth_headers(second_user["access_token"]))
    refused = _reply_send(client, second_user, conversation["id"], reply_to_id=first["id"])
    assert refused.status_code == 422, refused.text
