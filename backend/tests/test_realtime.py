"""Live messages over the websocket."""

from __future__ import annotations

import pytest
from starlette.websockets import WebSocketDisconnect

from tests.conftest import auth_headers


def _direct(client, account, username: str) -> dict:
    response = client.post(
        "/api/v1/conversations", json={"username": username}, headers=auth_headers(account["access_token"])
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_socket_rejects_a_missing_or_bad_token(client):
    with pytest.raises(WebSocketDisconnect) as excinfo:
        with client.websocket_connect("/api/v1/ws/messages?token=not-a-token") as websocket:
            websocket.receive_json()
    assert excinfo.value.code == 4401


def test_socket_accepts_a_valid_token_and_answers_ping(client, user):
    with client.websocket_connect(f"/api/v1/ws/messages?token={user['access_token']}") as websocket:
        ready = websocket.receive_json()
        assert ready["type"] == "ready"
        assert ready["user_id"] == user["user"]["id"]
        websocket.send_json({"type": "ping"})
        assert websocket.receive_json() == {"type": "pong"}


def test_message_sent_over_http_arrives_on_the_other_socket(client, user, second_user):
    conversation = _direct(client, user, second_user["user"]["username"])
    with client.websocket_connect(f"/api/v1/ws/messages?token={second_user['access_token']}") as socket:
        assert socket.receive_json()["type"] == "ready"
        response = client.post(
            f"/api/v1/conversations/{conversation['id']}/messages",
            json={"body": "live hello"},
            headers=auth_headers(user["access_token"]),
        )
        assert response.status_code == 201
        event = socket.receive_json()
        assert event["type"] == "message.created"
        assert event["conversation_id"] == conversation["id"]
        assert event["message"]["body"] == "live hello"
        assert event["message"]["sender_id"] == user["user"]["id"]


def test_message_sent_over_the_socket_is_stored_and_broadcast(client, user, second_user):
    conversation = _direct(client, user, second_user["user"]["username"])
    with client.websocket_connect(f"/api/v1/ws/messages?token={user['access_token']}") as sender:
        assert sender.receive_json()["type"] == "ready"
        with client.websocket_connect(f"/api/v1/ws/messages?token={second_user['access_token']}") as receiver:
            assert receiver.receive_json()["type"] == "ready"
            sender.send_json({"type": "message", "conversation_id": conversation["id"], "body": "over the wire"})
            event = receiver.receive_json()
            assert event["message"]["body"] == "over the wire"
            echo = sender.receive_json()
            assert echo["message"]["body"] == "over the wire"

    stored = client.get(
        f"/api/v1/conversations/{conversation['id']}/messages",
        headers=auth_headers(second_user["access_token"]),
    ).json()
    assert [item["body"] for item in stored["items"]] == ["over the wire"]


def test_socket_will_not_post_into_a_conversation_you_are_not_in(client, user, second_user):
    conversation = _direct(client, user, second_user["user"]["username"])
    stranger = client.post(
        "/api/v1/auth/register",
        json={
            "email": "socket-stranger@example.com",
            "username": "socketstranger",
            "display_name": "Socket Stranger",
            "password": "Str0ngPassw0rd!",
        },
        headers={"user-agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/124.0"},
    ).json()

    with client.websocket_connect(f"/api/v1/ws/messages?token={stranger['access_token']}") as socket:
        assert socket.receive_json()["type"] == "ready"
        socket.send_json({"type": "message", "conversation_id": conversation["id"], "body": "let me in"})
        error = socket.receive_json()
        assert error["type"] == "error"

    stored = client.get(
        f"/api/v1/conversations/{conversation['id']}/messages",
        headers=auth_headers(user["access_token"]),
    ).json()
    assert stored["items"] == []


def test_typing_indicator_reaches_the_other_participant(client, user, second_user):
    conversation = _direct(client, user, second_user["user"]["username"])
    with client.websocket_connect(f"/api/v1/ws/messages?token={second_user['access_token']}") as receiver:
        assert receiver.receive_json()["type"] == "ready"
        with client.websocket_connect(f"/api/v1/ws/messages?token={user['access_token']}") as sender:
            assert sender.receive_json()["type"] == "ready"
            sender.send_json({"type": "typing", "conversation_id": conversation["id"]})
            event = receiver.receive_json()
            assert event["type"] == "typing"
            assert event["conversation_id"] == conversation["id"]
