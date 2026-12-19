"""Groups: creation, privacy, joining, roles and group posts."""

from __future__ import annotations

from tests.conftest import auth_headers, png_bytes, register_user


def _group(client, account, **payload):
    body = {"name": "Cairo Runners", **payload}
    return client.post("/api/v1/groups", json=body, headers=auth_headers(account["access_token"]))


def _private_group(client, account, **payload):
    created = _group(client, account, privacy="private", **payload)
    assert created.status_code == 201, created.text
    return created.json()


def test_creating_a_group_makes_the_creator_its_owner(client, user):
    created = _group(client, user, description="  Evening runs by the Nile  ")
    assert created.status_code == 201, created.text
    group = created.json()
    assert group["name"] == "Cairo Runners"
    assert group["slug"] == "cairo-runners"
    assert group["description"] == "Evening runs by the Nile"
    assert group["privacy"] == "public"
    assert group["my_role"] == "owner"
    assert group["is_member"] is True and group["can_manage"] is True
    assert group["member_count"] == 1


def test_a_taken_slug_is_refused_but_a_duplicate_name_gets_its_own(client, user, second_user):
    assert _group(client, user, slug="runners").status_code == 201
    taken = _group(client, second_user, slug="runners")
    assert taken.status_code == 409
    # the same name twice: the second group gets a free address instead of a 409
    assert _group(client, user).status_code == 201
    derived = _group(client, second_user)
    assert derived.status_code == 201
    assert derived.json()["slug"] == "cairo-runners-2"


def test_slug_rules(client, user):
    assert _group(client, user, slug="No Spaces Here").status_code == 422
    assert _group(client, user, slug="ab").status_code == 422
    assert _group(client, user, slug="admin").status_code == 422
    assert _group(client, user, name="x").status_code == 422


def test_discover_lists_public_groups_only(client, user, second_user):
    public = _group(client, second_user, name="Public Club").json()
    private = _private_group(client, second_user, name="Secret Club")

    page = client.get("/api/v1/groups", headers=auth_headers(user["access_token"])).json()
    slugs = [item["slug"] for item in page["items"]]
    assert public["slug"] in slugs
    assert private["slug"] not in slugs

    # the owner still sees their own private group in the list
    own = client.get("/api/v1/groups", headers=auth_headers(second_user["access_token"])).json()
    assert private["slug"] in [item["slug"] for item in own["items"]]


def test_a_private_group_does_not_exist_for_a_stranger(client, user, second_user):
    group = _private_group(client, second_user)
    headers = auth_headers(user["access_token"])
    assert client.get(f"/api/v1/groups/{group['id']}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/groups/{group['id']}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/groups/{group['id']}/members", headers=headers).status_code == 404
    assert client.get(f"/api/v1/groups/by-slug/{group['slug']}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/groups/{group['id']}/posts", headers=headers).status_code == 404


def test_joining_a_public_group_is_immediate(client, user, second_user):
    group = _group(client, second_user).json()
    headers = auth_headers(user["access_token"])
    joined = client.post(f"/api/v1/groups/{group['id']}/join", json={}, headers=headers)
    assert joined.status_code == 201, joined.text
    assert joined.json()["status"] == "joined"
    assert joined.json()["group"]["my_role"] == "member"
    assert joined.json()["group"]["member_count"] == 2
    assert client.post(f"/api/v1/groups/{group['id']}/join", json={}, headers=headers).status_code == 409


def test_a_private_group_needs_an_approved_request(client, user, second_user):
    group = _private_group(client, second_user)
    member = auth_headers(user["access_token"])
    owner = auth_headers(second_user["access_token"])

    asked = client.post(f"/api/v1/groups/{group['id']}/join", json={"message": "I run too"}, headers=member)
    assert asked.status_code == 201, asked.text
    assert asked.json()["status"] == "requested"
    assert asked.json()["request_id"]
    assert client.get(f"/api/v1/groups/{group['id']}", headers=member).status_code == 404

    waiting = client.get(f"/api/v1/groups/{group['id']}/requests", headers=owner).json()
    assert [item["message"] for item in waiting] == ["I run too"]

    approved = client.post(
        f"/api/v1/groups/{group['id']}/requests/{asked.json()['request_id']}/approve", headers=owner
    )
    assert approved.status_code == 200, approved.text
    assert client.get(f"/api/v1/groups/{group['id']}", headers=member).status_code == 200
    assert client.get(f"/api/v1/groups/{group['id']}", headers=member).json()["my_role"] == "member"


def test_a_declined_request_does_not_add_the_member_and_can_be_reopened(client, user, second_user):
    group = _private_group(client, second_user)
    member = auth_headers(user["access_token"])
    owner = auth_headers(second_user["access_token"])
    request_id = client.post(f"/api/v1/groups/{group['id']}/join", json={}, headers=member).json()["request_id"]

    assert client.post(f"/api/v1/groups/{group['id']}/requests/{request_id}/decline", headers=owner).status_code == 200
    assert client.get(f"/api/v1/groups/{group['id']}", headers=member).status_code == 404

    again = client.post(f"/api/v1/groups/{group['id']}/join", json={"message": "please"}, headers=member)
    assert again.status_code == 201
    assert again.json()["request_id"] == request_id


def test_only_managers_see_and_decide_requests(client, user, second_user):
    group = _private_group(client, second_user)
    member = auth_headers(user["access_token"])
    request_id = client.post(f"/api/v1/groups/{group['id']}/join", json={}, headers=member).json()["request_id"]

    assert client.get(f"/api/v1/groups/{group['id']}/requests", headers=member).status_code in (403, 404)
    assert client.post(
        f"/api/v1/groups/{group['id']}/requests/{request_id}/approve", headers=member
    ).status_code in (403, 404)


def test_group_posts_are_for_members_and_follow_the_group(client, user, second_user):
    group = _group(client, second_user).json()
    member = auth_headers(user["access_token"])
    owner = auth_headers(second_user["access_token"])

    outside = client.post(
        f"/api/v1/groups/{group['id']}/posts", json={"body": "not a member"}, headers=member
    )
    assert outside.status_code == 403

    client.post(f"/api/v1/groups/{group['id']}/join", json={}, headers=member)
    posted = client.post(f"/api/v1/groups/{group['id']}/posts", json={"body": " 5k tonight "}, headers=member)
    assert posted.status_code == 201, posted.text
    assert posted.json()["items"][0]["body"] == "5k tonight"

    page = client.get(f"/api/v1/groups/{group['id']}/posts", headers=owner).json()
    assert [item["body"] for item in page["items"]] == ["5k tonight"]

    # a group post is not a profile post: it does not show up on the author's timeline
    timeline = client.get(f"/api/v1/users/{user['user']['username']}/posts", headers=owner).json()
    assert timeline["items"] == []


def test_a_private_groups_post_is_not_readable_from_outside(client, user, second_user):
    group = _private_group(client, second_user)
    owner = auth_headers(second_user["access_token"])
    post = client.post(f"/api/v1/groups/{group['id']}/posts", json={"body": "secret plan"}, headers=owner).json()
    post_id = post["items"][0]["id"]

    stranger = register_user(client)
    stranger_headers = auth_headers(stranger["access_token"])
    assert client.get(f"/api/v1/posts/{post_id}", headers=stranger_headers).status_code == 404
    assert client.get(f"/api/v1/groups/{group['id']}/posts", headers=stranger_headers).status_code == 404
    # even the author's own follower cannot read it from outside the group
    follower = register_user(client)
    client.post(
        f"/api/v1/users/{second_user['user']['username']}/follow", headers=auth_headers(follower["access_token"])
    )
    assert client.get(f"/api/v1/posts/{post_id}", headers=auth_headers(follower["access_token"])).status_code == 404


def test_leaving_and_owner_cannot_leave(client, user, second_user):
    group = _group(client, second_user).json()
    member = auth_headers(user["access_token"])
    client.post(f"/api/v1/groups/{group['id']}/join", json={}, headers=member)
    assert client.delete(f"/api/v1/groups/{group['id']}/join", headers=member).status_code == 200
    assert client.get(f"/api/v1/groups/{group['id']}", headers=member).json()["my_role"] is None

    assert client.delete(
        f"/api/v1/groups/{group['id']}/join", headers=auth_headers(second_user["access_token"])
    ).status_code == 409


def test_roles_and_removal(client, user, second_user):
    group = _group(client, second_user).json()
    owner = auth_headers(second_user["access_token"])
    member = auth_headers(user["access_token"])
    client.post(f"/api/v1/groups/{group['id']}/join", json={}, headers=member)
    member_id = user["user"]["id"]

    promoted = client.patch(
        f"/api/v1/groups/{group['id']}/members/{member_id}", json={"role": "admin"}, headers=owner
    )
    assert promoted.status_code == 200, promoted.text
    members = client.get(f"/api/v1/groups/{group['id']}/members", headers=owner).json()
    assert {item["user"]["id"]: item["role"] for item in members["items"]}[member_id] == "admin"

    # an admin cannot demote or remove the owner
    assert client.delete(
        f"/api/v1/groups/{group['id']}/members/{second_user['user']['id']}", headers=member
    ).status_code == 409
    assert client.delete(f"/api/v1/groups/{group['id']}/members/{member_id}", headers=owner).status_code == 200


def test_only_the_owner_deletes_and_privacy_is_owner_only(client, user, second_user):
    group = _group(client, second_user).json()
    member = auth_headers(user["access_token"])
    owner = auth_headers(second_user["access_token"])
    client.post(f"/api/v1/groups/{group['id']}/join", json={}, headers=member)

    assert client.patch(
        f"/api/v1/groups/{group['id']}", json={"privacy": "private"}, headers=member
    ).status_code == 403
    assert client.delete(f"/api/v1/groups/{group['id']}", headers=member).status_code == 403

    renamed = client.patch(f"/api/v1/groups/{group['id']}", json={"name": "Nile Runners"}, headers=owner)
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Nile Runners"

    assert client.delete(f"/api/v1/groups/{group['id']}", headers=owner).status_code == 200
    assert client.get(f"/api/v1/groups/{group['id']}", headers=owner).status_code == 404


def test_a_group_post_can_carry_an_attachment(client, user, second_user):
    group = _group(client, second_user).json()
    headers = auth_headers(second_user["access_token"])
    upload = client.post(
        "/api/v1/media/attachments", files={"file": ("a.png", png_bytes(), "image/png")}, headers=headers
    )
    media_id = upload.json()["id"]
    posted = client.post(
        f"/api/v1/groups/{group['id']}/posts", json={"body": "route map", "media_ids": [media_id]}, headers=headers
    )
    assert posted.status_code == 201, posted.text
    assert posted.json()["items"][0]["media"][0]["id"] == media_id


def _upload_picture(client, account, *, colour=(120, 60, 220)) -> str:
    from tests.conftest import png_bytes

    response = client.post(
        "/api/v1/media/attachments",
        files={"file": ("group.png", png_bytes(colour=colour), "image/png")},
        headers=auth_headers(account["access_token"]),
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_a_group_can_carry_an_avatar_and_a_cover(client, user):
    group = client.post("/api/v1/groups", json={"name": "Picture Group"}, headers=auth_headers(user["access_token"])).json()
    avatar = _upload_picture(client, user)
    cover = _upload_picture(client, user, colour=(20, 20, 40))

    updated = client.patch(
        f"/api/v1/groups/{group['id']}",
        json={"avatar_id": avatar, "cover_id": cover},
        headers=auth_headers(user["access_token"]),
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["avatar"]["id"] == avatar
    assert body["cover"]["id"] == cover
    # Uploads are re-encoded to webp, so the type is the stored one, not the sent one.
    assert body["avatar"]["mime_type"] == "image/webp"

    cleared = client.patch(
        f"/api/v1/groups/{group['id']}",
        json={"avatar_id": None},
        headers=auth_headers(user["access_token"]),
    )
    assert cleared.status_code == 200
    assert cleared.json()["avatar"] is None
    assert cleared.json()["cover"]["id"] == cover


def test_only_an_image_the_manager_uploaded_can_be_the_group_picture(client, user, second_user):
    group = client.post("/api/v1/groups", json={"name": "Strict Group"}, headers=auth_headers(user["access_token"])).json()
    stranger_media = _upload_picture(client, second_user)

    refused = client.patch(
        f"/api/v1/groups/{group['id']}",
        json={"avatar_id": stranger_media},
        headers=auth_headers(user["access_token"]),
    )
    assert refused.status_code == 422, refused.text

    not_a_manager = client.patch(
        f"/api/v1/groups/{group['id']}",
        json={"avatar_id": _upload_picture(client, user)},
        headers=auth_headers(second_user["access_token"]),
    )
    assert not_a_manager.status_code in (403, 404), not_a_manager.text
