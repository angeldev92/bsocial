"""Where a post came from: a group's name travels with the post, never past its walls."""

from __future__ import annotations

from tests.conftest import auth_headers


def _group(client, owner, **payload):
    created = client.post(
        "/api/v1/groups", json={"name": "Harbour Club", **payload}, headers=auth_headers(owner["access_token"])
    )
    assert created.status_code == 201, created.text
    return created.json()


def _group_post(client, owner, group_id, body="group news"):
    created = client.post(
        f"/api/v1/groups/{group_id}/posts", json={"body": body}, headers=auth_headers(owner["access_token"])
    )
    assert created.status_code == 201, created.text
    return created.json()["items"][0]


def test_a_group_post_carries_its_group_name_and_address(client, user, second_user):
    group = _group(client, second_user)
    post = _group_post(client, second_user, group["id"])
    assert post["source"] == {"kind": "group", "name": "Harbour Club", "slug": group["slug"]}

    page = client.get(f"/api/v1/groups/{group['id']}/posts", headers=auth_headers(second_user["access_token"])).json()
    assert page["items"][0]["source"]["name"] == "Harbour Club"


def test_a_personal_post_has_no_source(client, user):
    created = client.post("/api/v1/posts", json={"body": "just me"}, headers=auth_headers(user["access_token"]))
    assert created.status_code == 201
    assert created.json()["source"] is None

    feed = client.get("/api/v1/feed", params={"scope": "discover"}, headers=auth_headers(user["access_token"])).json()
    assert feed["items"][0]["source"] is None


def test_the_source_is_attribution_not_a_visibility_widener(client, user, second_user):
    """A member sees the group's name on the post; a stranger sees no post at all."""
    group = _group(client, second_user, privacy="private")
    post = _group_post(client, second_user, group["id"])
    assert post["source"]["kind"] == "group"

    stranger = auth_headers(user["access_token"])
    assert client.get(f"/api/v1/posts/{post['id']}", headers=stranger).status_code == 404
    found = client.get("/api/v1/search", params={"q": "group news"}, headers=stranger).json()
    assert found["posts"] == []


def test_search_results_carry_the_group_name_for_a_member(client, user, second_user):
    group = _group(client, second_user, privacy="private")
    _group_post(client, second_user, group["id"], body="locker code changed")

    request = client.post(f"/api/v1/groups/{group['id']}/join", json={}, headers=auth_headers(user["access_token"])).json()
    client.post(
        f"/api/v1/groups/{group['id']}/requests/{request['request_id']}/approve",
        headers=auth_headers(second_user["access_token"]),
    )
    found = client.get(
        "/api/v1/search", params={"q": "locker code", "type": "posts"}, headers=auth_headers(user["access_token"])
    ).json()
    assert found["posts"][0]["source"]["name"] == "Harbour Club"


def test_a_deleted_group_leaves_no_name_behind(client, second_user):
    group = _group(client, second_user)
    post = _group_post(client, second_user, group["id"])
    owner = auth_headers(second_user["access_token"])
    client.delete(f"/api/v1/groups/{group['id']}", headers=owner)

    # the post is gone with the group, and nothing answers with the old name
    assert client.get(f"/api/v1/posts/{post['id']}", headers=owner).status_code == 404
