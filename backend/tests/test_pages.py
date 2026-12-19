"""Pages: identity, followers, roles, posts as the page, and real numbers."""

from __future__ import annotations

from tests.conftest import auth_headers


def _create(client, account, **overrides):
    payload = {"name": "Nile Coffee Roasters", "category": "business", "about": "Small roastery in Alexandria."}
    payload.update(overrides)
    return client.post("/api/v1/pages", json=payload, headers=auth_headers(account["access_token"]))


def _follow(client, account, page_id):
    return client.post(f"/api/v1/pages/{page_id}/follow", headers=auth_headers(account["access_token"]))


def _post_as_page(client, account, page_id, body="Fresh beans landed this morning."):
    return client.post(
        f"/api/v1/pages/{page_id}/posts",
        json={"body": body},
        headers=auth_headers(account["access_token"]),
    )


def test_creating_a_page_makes_the_creator_its_owner(client, user):
    created = _create(client, user)
    assert created.status_code == 201, created.text
    page = created.json()
    assert page["slug"] == "nile-coffee-roasters"
    assert page["my_role"] == "owner"
    assert page["can_manage"] is True
    assert page["follower_count"] == 1
    assert page["is_following"] is True


def test_a_page_is_public_and_anyone_may_follow_it(client, user, second_user):
    page = _create(client, user).json()
    seen = client.get(f"/api/v1/pages/{page['id']}", headers=auth_headers(second_user["access_token"]))
    assert seen.status_code == 200
    assert seen.json()["my_role"] is None
    assert seen.json()["can_post"] is False

    followed = _follow(client, second_user, page["id"])
    assert followed.status_code == 200, followed.text
    assert followed.json()["follower_count"] == 2
    assert followed.json()["is_following"] is True

    # following twice is a conflict, not a second membership
    assert _follow(client, second_user, page["id"]).status_code == 409


def test_only_the_team_can_post_as_the_page(client, user, second_user):
    page = _create(client, user).json()
    _follow(client, second_user, page["id"])
    assert _post_as_page(client, second_user, page["id"]).status_code == 403
    mine = _post_as_page(client, user, page["id"])
    assert mine.status_code == 201, mine.text
    assert mine.json()["items"][0]["source"] == {
        "kind": "page",
        "name": "Nile Coffee Roasters",
        "slug": page["slug"],
    }


def test_an_editor_can_post_but_not_change_the_page(client, user, second_user, db):
    page = _create(client, user).json()
    _follow(client, second_user, page["id"])
    promoted = client.patch(
        f"/api/v1/pages/{page['id']}/team/{second_user['user']['id']}",
        json={"role": "moderator"},
        headers=auth_headers(user["access_token"]),
    )
    assert promoted.status_code == 200, promoted.text
    assert _post_as_page(client, second_user, page["id"]).status_code == 201
    refused = client.patch(
        f"/api/v1/pages/{page['id']}",
        json={"about": "hijacked"},
        headers=auth_headers(second_user["access_token"]),
    )
    assert refused.status_code == 403


def test_only_the_owner_changes_roles_and_the_owner_stays(client, user, second_user):
    page = _create(client, user).json()
    _follow(client, second_user, page["id"])
    stranger_promotes = client.patch(
        f"/api/v1/pages/{page['id']}/team/{second_user['user']['id']}",
        json={"role": "admin"},
        headers=auth_headers(second_user["access_token"]),
    )
    assert stranger_promotes.status_code == 403
    owner_demotes_self = client.patch(
        f"/api/v1/pages/{page['id']}/team/{user['user']['id']}",
        json={"role": "member"},
        headers=auth_headers(user["access_token"]),
    )
    assert owner_demotes_self.status_code == 409


def test_a_followed_page_speaks_into_the_personal_feed(client, user, second_user):
    page = _create(client, user).json()
    _post_as_page(client, user, page["id"], "Roasting day: Ethiopia Guji.")
    before = client.get(
        "/api/v1/feed?scope=following", headers=auth_headers(second_user["access_token"])
    ).json()
    assert [item["body"] for item in before["items"]] == []

    _follow(client, second_user, page["id"])
    after = client.get(
        "/api/v1/feed?scope=following", headers=auth_headers(second_user["access_token"])
    ).json()
    assert [item["body"] for item in after["items"]] == ["Roasting day: Ethiopia Guji."]
    assert after["items"][0]["source"]["kind"] == "page"


def test_a_deleted_page_takes_its_posts_and_name_with_it(client, user, second_user):
    page = _create(client, user).json()
    post = _post_as_page(client, user, page["id"]).json()["items"][0]
    assert client.delete(
        f"/api/v1/pages/{page['id']}", headers=auth_headers(user["access_token"])
    ).status_code == 200
    assert client.get(f"/api/v1/pages/{page['id']}", headers=auth_headers(user["access_token"])).status_code == 404
    assert client.get(
        f"/api/v1/posts/{post['id']}", headers=auth_headers(second_user["access_token"])
    ).status_code == 404
    found = client.get("/api/v1/search?q=Coffee", headers=auth_headers(second_user["access_token"])).json()
    assert found["pages"] == []
    assert found["totals"]["pages"] == 0


def test_only_the_owner_deletes_the_page(client, user, second_user):
    page = _create(client, user).json()
    _follow(client, second_user, page["id"])
    client.patch(
        f"/api/v1/pages/{page['id']}/team/{second_user['user']['id']}",
        json={"role": "admin"},
        headers=auth_headers(user["access_token"]),
    )
    assert client.delete(
        f"/api/v1/pages/{page['id']}", headers=auth_headers(second_user["access_token"])
    ).status_code == 403


def test_analytics_are_real_numbers_and_only_for_the_team(client, user, second_user):
    page = _create(client, user).json()
    _follow(client, second_user, page["id"])
    created = _post_as_page(client, user, page["id"]).json()["items"][0]
    client.put(
        f"/api/v1/posts/{created['id']}/reaction",
        json={"kind": "like"},
        headers=auth_headers(second_user["access_token"]),
    )
    client.post(
        f"/api/v1/posts/{created['id']}/comments",
        json={"body": "Do you ship to Cairo?"},
        headers=auth_headers(second_user["access_token"]),
    )

    mine = client.get(
        f"/api/v1/pages/{page['id']}/analytics", headers=auth_headers(user["access_token"])
    )
    assert mine.status_code == 200, mine.text
    data = mine.json()
    assert data["followers"] == 2
    assert data["posts"] == 1
    assert data["reactions"] == 1
    assert data["comments"] == 1
    assert data["top_posts"][0]["id"] == created["id"]

    theirs = client.get(
        f"/api/v1/pages/{page['id']}/analytics", headers=auth_headers(second_user["access_token"])
    )
    assert theirs.status_code == 403


def test_pages_show_up_in_search_and_on_their_own_address(client, user, second_user):
    page = _create(client, user, slug="nile-roast").json()
    found = client.get("/api/v1/search?q=Nile", headers=auth_headers(second_user["access_token"])).json()
    assert [item["slug"] for item in found["pages"]] == ["nile-roast"]
    assert found["totals"]["pages"] == 1

    by_slug = client.get(f"/api/v1/pages/by-slug/{page['slug']}", headers=auth_headers(second_user["access_token"]))
    assert by_slug.status_code == 200
    assert by_slug.json()["name"] == "Nile Coffee Roasters"

    listing = client.get("/api/v1/pages", headers=auth_headers(second_user["access_token"])).json()
    assert listing["total"] == 1


def test_a_page_address_must_be_unique_and_sane(client, user, second_user):
    assert _create(client, user, slug="nile-roast").status_code == 201
    assert _create(client, second_user, slug="nile-roast").status_code == 409
    assert _create(client, second_user, slug="api").status_code == 422
    assert _create(client, second_user, slug="x").status_code == 422


def test_page_team_is_private_to_the_team(client, user, second_user):
    page = _create(client, user).json()
    _follow(client, second_user, page["id"])
    assert client.get(
        f"/api/v1/pages/{page['id']}/team", headers=auth_headers(second_user["access_token"])
    ).status_code == 403
    team = client.get(f"/api/v1/pages/{page['id']}/team", headers=auth_headers(user["access_token"]))
    assert team.status_code == 200
    assert {row["role"] for row in team.json()["items"]} == {"owner", "member"}


def test_a_personal_page_and_a_creator_page_are_just_categories(client, user):
    assert _create(client, user, name="Layla the potter", category="creator").json()["category"] == "creator"
    assert _create(client, user, name="Layla", category="personal").json()["category"] == "personal"


def test_a_page_can_carry_an_avatar_and_a_cover(client, user):
    from tests.conftest import png_bytes

    page = client.post("/api/v1/pages", json={"name": "Picture Page"}, headers=auth_headers(user["access_token"])).json()
    uploaded = client.post(
        "/api/v1/media/attachments",
        files={"file": ("page.png", png_bytes(), "image/png")},
        headers=auth_headers(user["access_token"]),
    )
    assert uploaded.status_code == 201, uploaded.text
    media = uploaded.json()["id"]

    updated = client.patch(
        f"/api/v1/pages/{page['id']}",
        json={"avatar_id": media, "cover_id": media},
        headers=auth_headers(user["access_token"]),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["avatar"]["id"] == media
    assert updated.json()["cover"]["id"] == media
