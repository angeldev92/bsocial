"""The two privacy switches that used to be stored and ignored.

`who_can_follow` and `who_can_message` were shown in the account settings and never read by
any service, so the switch did nothing. These tests pin the behaviour they promise now, and
the last one pins what must keep working: a conversation that already exists is not cut off.
"""

from __future__ import annotations

from tests.conftest import auth_headers, befriend


def _set(client, account, **settings) -> None:
    response = client.patch("/api/v1/me/settings", json=settings, headers=auth_headers(account["access_token"]))
    assert response.status_code == 200, response.text


def test_only_existing_followers_can_follow_when_the_setting_says_so(client, user, second_user):
    _set(client, user, who_can_follow="followers")
    target = user["user"]["username"]

    refused = client.post(f"/api/v1/users/{target}/follow", headers=auth_headers(second_user["access_token"]))
    assert refused.status_code == 403, refused.text
    assert "followers" in refused.text

    profile = client.get(f"/api/v1/users/{target}", headers=auth_headers(second_user["access_token"])).json()
    assert profile["followers_count"] == 0

    # Opened again, the same request goes through, so the refusal was the setting and not
    # something else about the two accounts.
    _set(client, user, who_can_follow="everyone")
    allowed = client.post(f"/api/v1/users/{target}/follow", headers=auth_headers(second_user["access_token"]))
    assert allowed.status_code in (200, 201), allowed.text


def test_a_follow_that_already_exists_is_still_a_conflict_not_a_privacy_error(client, user, second_user):
    target = user["user"]["username"]
    first = client.post(f"/api/v1/users/{target}/follow", headers=auth_headers(second_user["access_token"]))
    assert first.status_code in (200, 201), first.text

    _set(client, user, who_can_follow="followers")
    again = client.post(f"/api/v1/users/{target}/follow", headers=auth_headers(second_user["access_token"]))
    assert again.status_code == 409, again.text


def test_a_stranger_cannot_open_a_conversation_when_messages_are_followers_only(client, user, second_user):
    _set(client, user, who_can_message="followers")

    refused = client.post(
        "/api/v1/conversations",
        json={"username": user["user"]["username"]},
        headers=auth_headers(second_user["access_token"]),
    )
    assert refused.status_code == 403, refused.text
    assert "followers" in refused.text

    # A follower is allowed: the switch names followers, so it has to mean them.
    followed = client.post(
        f"/api/v1/users/{user['user']['username']}/follow", headers=auth_headers(second_user["access_token"])
    )
    assert followed.status_code in (200, 201), followed.text

    allowed = client.post(
        "/api/v1/conversations",
        json={"username": user["user"]["username"]},
        headers=auth_headers(second_user["access_token"]),
    )
    assert allowed.status_code == 201, allowed.text


def test_friends_are_never_blocked_by_the_message_setting(client, user, second_user):
    befriend(client, user, second_user)
    _set(client, user, who_can_message="followers")

    opened = client.post(
        "/api/v1/conversations",
        json={"username": user["user"]["username"]},
        headers=auth_headers(second_user["access_token"]),
    )
    assert opened.status_code == 201, opened.text


def test_an_existing_conversation_survives_the_setting_being_closed(client, user, second_user):
    opened = client.post(
        "/api/v1/conversations",
        json={"username": user["user"]["username"]},
        headers=auth_headers(second_user["access_token"]),
    )
    assert opened.status_code == 201, opened.text
    conversation_id = opened.json()["id"]

    _set(client, user, who_can_message="followers")
    sent = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"body": "this thread already exists"},
        headers=auth_headers(second_user["access_token"]),
    )
    assert sent.status_code == 201, sent.text
