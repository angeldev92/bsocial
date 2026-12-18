"""Invite links: how a nonmember can ask to join a private group without seeing inside.

A private group is invisible by design. The only way in is a link the group's own
managers hand out, and that link shows a card, not the group.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tests.conftest import auth_headers


def _private_group(client, owner, **payload):
    created = client.post(
        "/api/v1/groups",
        json={"name": "Quiet Room", "privacy": "private", "rules": "no shouting", **payload},
        headers=auth_headers(owner["access_token"]),
    )
    assert created.status_code == 201, created.text
    return created.json()


def _invite(client, owner, group_id):
    return client.post(f"/api/v1/groups/{group_id}/invites", json={}, headers=auth_headers(owner["access_token"]))


def test_an_invite_card_shows_only_the_public_face_of_a_private_group(client, user, second_user):
    group = _private_group(client, second_user)
    invite = _invite(client, second_user, group["id"])
    assert invite.status_code == 201, invite.text
    token = invite.json()["token"]

    stranger = auth_headers(user["access_token"])
    card = client.get(f"/api/v1/groups/invite/{token}", headers=stranger)
    assert card.status_code == 200, card.text
    body = card.json()
    assert body["name"] == "Quiet Room"
    assert body["privacy"] == "private"
    # nothing from inside the group: no counts, no rules, no members, no posts
    assert "member_count" not in body
    assert "rules" not in body
    assert set(body) == {"name", "description", "privacy", "requires_approval", "is_member", "request_pending"}
    assert body["requires_approval"] is True
    assert body["is_member"] is False

    # and the group itself is still closed to them
    assert client.get(f"/api/v1/groups/{group['id']}", headers=stranger).status_code == 404
    # there is no slug route at all, so a slug cannot be used to discover a group
    assert client.get(f"/api/v1/groups/{group['slug']}", headers=stranger).status_code == 422
    assert client.get(f"/api/v1/groups/by-slug/{group['slug']}", headers=stranger).status_code == 404


def test_a_nonmember_can_ask_to_join_from_an_invite(client, user, second_user):
    group = _private_group(client, second_user)
    token = _invite(client, second_user, group["id"]).json()["token"]
    member = auth_headers(user["access_token"])

    asked = client.post(f"/api/v1/groups/invite/{token}/join", json={"message": "please"}, headers=member)
    assert asked.status_code == 201, asked.text
    assert asked.json()["status"] == "requested"
    assert client.get(f"/api/v1/groups/{group['id']}", headers=member).status_code == 404

    owner = auth_headers(second_user["access_token"])
    waiting = client.get(f"/api/v1/groups/{group['id']}/requests", headers=owner).json()
    assert [item["message"] for item in waiting] == ["please"]

    client.post(f"/api/v1/groups/{group['id']}/requests/{waiting[0]['id']}/approve", headers=owner)
    assert client.get(f"/api/v1/groups/{group['id']}", headers=member).status_code == 200


def test_only_managers_can_create_or_revoke_invites(client, user, second_user):
    group = _private_group(client, second_user)
    stranger = auth_headers(user["access_token"])
    # a private group does not exist for a stranger, so this is a 404, not a 403
    assert client.post(f"/api/v1/groups/{group['id']}/invites", json={}, headers=stranger).status_code == 404

    invite = _invite(client, second_user, group["id"]).json()
    assert client.delete(
        f"/api/v1/groups/{group['id']}/invites/{invite['id']}", headers=stranger
    ).status_code == 404

    owner = auth_headers(second_user["access_token"])
    assert client.delete(f"/api/v1/groups/{group['id']}/invites/{invite['id']}", headers=owner).status_code == 200
    assert client.get(f"/api/v1/groups/invite/{invite['token']}", headers=stranger).status_code == 404


def test_an_expired_or_unknown_token_is_not_found(client, user, second_user, db):
    from app.models import GroupInvite

    group = _private_group(client, second_user)
    invite = _invite(client, second_user, group["id"]).json()
    row = db.get(GroupInvite, invite["id"])
    row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()

    stranger = auth_headers(user["access_token"])
    assert client.get(f"/api/v1/groups/invite/{invite['token']}", headers=stranger).status_code == 404
    assert client.post(f"/api/v1/groups/invite/{invite['token']}/join", json={}, headers=stranger).status_code == 404
    assert client.get("/api/v1/groups/invite/not-a-real-token", headers=stranger).status_code == 404


def test_tokens_are_long_and_different_every_time(client, second_user):
    group = _private_group(client, second_user)
    first = _invite(client, second_user, group["id"]).json()
    second = _invite(client, second_user, group["id"]).json()
    assert len(first["token"]) >= 32
    assert first["token"] != second["token"]


def test_only_a_hash_of_the_token_is_stored(client, second_user, db):
    from app.models import GroupInvite

    group = _private_group(client, second_user)
    invite = _invite(client, second_user, group["id"]).json()
    row = db.get(GroupInvite, invite["id"])
    assert row.token_hash != invite["token"]
    assert len(row.token_hash) == 64
    assert invite["token"] not in row.token_hash


def test_an_invite_alone_never_opens_the_group(client, user, second_user):
    """A valid invite proves an invitation; it is not a key to the content."""
    group = _private_group(client, second_user)
    token = _invite(client, second_user, group["id"]).json()["token"]
    stranger = auth_headers(user["access_token"])
    assert client.get(f"/api/v1/groups/invite/{token}", headers=stranger).status_code == 200
    for path in (
        f"/api/v1/groups/{group['id']}",
        f"/api/v1/groups/{group['id']}/posts",
        f"/api/v1/groups/{group['id']}/members",
        f"/api/v1/groups/{group['id']}/requests",
    ):
        assert client.get(path, headers=stranger).status_code in (403, 404), path


def test_an_invite_needs_a_signed_in_viewer(client, user, second_user):
    group = _private_group(client, second_user)
    token = _invite(client, second_user, group["id"]).json()["token"]
    assert client.get(f"/api/v1/groups/invite/{token}").status_code == 401
    assert client.post(f"/api/v1/groups/invite/{token}/join", json={}).status_code == 401


def test_an_invite_to_a_public_group_joins_at_once(client, user, second_user):
    created = client.post(
        "/api/v1/groups", json={"name": "Open Room"}, headers=auth_headers(second_user["access_token"])
    ).json()
    token = _invite(client, second_user, created["id"]).json()["token"]
    joined = client.post(
        f"/api/v1/groups/invite/{token}/join", json={}, headers=auth_headers(user["access_token"])
    )
    assert joined.status_code == 201, joined.text
    assert joined.json()["status"] == "joined"


def test_a_deleted_group_takes_its_invites_with_it(client, user, second_user):
    group = _private_group(client, second_user)
    token = _invite(client, second_user, group["id"]).json()["token"]
    owner = auth_headers(second_user["access_token"])
    assert client.delete(f"/api/v1/groups/{group['id']}", headers=owner).status_code == 200
    assert client.get(
        f"/api/v1/groups/invite/{token}", headers=auth_headers(user["access_token"])
    ).status_code == 404
