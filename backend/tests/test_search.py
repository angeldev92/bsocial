"""Global search: what each section returns, and what it must never return.

Every section is filtered by the same permission rules as its own feature, so search
cannot become a way around a private profile, a private group or a block.
"""

from __future__ import annotations

from tests.conftest import auth_headers, mp4_bytes, register_user


def _search(client, account, **params) -> dict:
    response = client.get("/api/v1/search", params=params, headers=auth_headers(account["access_token"]))
    assert response.status_code == 200, response.text
    return response.json()


def _post(client, account, body: str, **extra) -> dict:
    response = client.post(
        "/api/v1/posts",
        json={"body": body, **extra},
        headers=auth_headers(account["access_token"]),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_search_finds_people_by_name_and_username(client, user, second_user):
    found = _search(client, user, q=second_user["user"]["display_name"])
    usernames = [item["username"] for item in found["people"]]
    assert second_user["user"]["username"] in usernames

    by_handle = _search(client, user, q=second_user["user"]["username"][:6])
    assert second_user["user"]["username"] in [item["username"] for item in by_handle["people"]]


def test_search_is_case_insensitive(client, user, second_user):
    upper = _search(client, user, q=second_user["user"]["display_name"].upper())
    assert upper["people"], "an upper-case query must still match"


def test_search_finds_posts_by_words_in_the_body(client, user):
    post = _post(client, user, "Sunrise over the corniche this morning")
    found = _search(client, user, q="corniche")
    assert post["id"] in [item["id"] for item in found["posts"]]


def test_a_private_profile_is_not_searchable_by_a_stranger(client, user, second_user):
    _post(client, second_user, "quiet announcement about a private life")
    client.patch(
        "/api/v1/me/profile",
        json={"visibility": "private"},
        headers=auth_headers(second_user["access_token"]),
    )
    found = _search(client, user, q="announcement")
    assert found["posts"] == []
    assert second_user["user"]["username"] not in [item["username"] for item in found["people"]]


def test_a_blocked_persons_content_is_not_searchable(client, user, second_user):
    _post(client, second_user, "gathering by the harbour tonight")
    client.post(f"/api/v1/users/{second_user['user']['username']}/block", headers=auth_headers(user["access_token"]))
    found = _search(client, user, q="harbour")
    assert found["posts"] == []


def test_search_finds_groups_and_hides_private_ones(client, user, second_user):
    headers = auth_headers(second_user["access_token"])
    public = client.post(
        "/api/v1/groups", json={"name": "Harbour Swimmers", "privacy": "public"}, headers=headers
    ).json()
    private = client.post(
        "/api/v1/groups", json={"name": "Harbour Secrets", "privacy": "private"}, headers=headers
    ).json()

    found = _search(client, user, q="Harbour", type="groups")
    slugs = [item["slug"] for item in found["groups"]]
    assert public["slug"] in slugs
    assert private["slug"] not in slugs


def test_search_finds_reels_by_caption_and_by_hashtag(client, user):
    upload = client.post(
        "/api/v1/media/attachments",
        files={"file": ("clip.mp4", mp4_bytes(), "video/mp4")},
        headers=auth_headers(user["access_token"]),
    )
    reel = client.post(
        "/api/v1/reels",
        json={"media_id": upload.json()["id"], "caption": "Night swim at the harbour #harbourlife"},
        headers=auth_headers(user["access_token"]),
    ).json()

    by_word = _search(client, user, q="harbour", type="reels")
    assert reel["id"] in [item["id"] for item in by_word["reels"]]

    by_tag = _search(client, user, q="#harbourlife", type="reels")
    assert reel["id"] in [item["id"] for item in by_tag["reels"]]


def test_a_type_filter_returns_only_that_section(client, user, second_user):
    _post(client, user, "harbour walk notes")
    client.post(
        "/api/v1/groups", json={"name": "Harbour Club", "privacy": "public"},
        headers=auth_headers(second_user["access_token"]),
    )
    only_people = _search(client, user, q="harbour", type="people")
    assert only_people["posts"] == [] and only_people["groups"] == []
    only_posts = _search(client, user, q="harbour", type="posts")
    assert only_posts["people"] == [] and only_posts["groups"] == []


def test_an_empty_query_is_refused(client, user):
    response = client.get("/api/v1/search", params={"q": "   "}, headers=auth_headers(user["access_token"]))
    assert response.status_code == 422


def test_results_are_paged(client, user):
    for index in range(5):
        _post(client, user, f"harbour note number {index}")
    first = _search(client, user, q="harbour", type="posts", limit=2)
    assert len(first["posts"]) == 2
    second = _search(client, user, q="harbour", type="posts", limit=2, offset=2)
    ids = {item["id"] for item in first["posts"]}
    assert ids.isdisjoint({item["id"] for item in second["posts"]})


def test_search_needs_a_signed_in_viewer(client, user):
    response = client.get("/api/v1/search", params={"q": "harbour"})
    assert response.status_code == 401


def test_a_group_post_does_not_land_in_the_personal_feed(client, user, second_user):
    owner = auth_headers(second_user["access_token"])
    group = client.post("/api/v1/groups", json={"name": "Harbour Feed", "privacy": "public"}, headers=owner).json()
    client.post(f"/api/v1/groups/{group['id']}/posts", json={"body": "harbour feed post"}, headers=owner)
    feed = client.get("/api/v1/feed", params={"scope": "discover"}, headers=auth_headers(user["access_token"])).json()
    assert "harbour feed post" not in [item["body"] for item in feed["items"]]


def test_group_posts_are_searchable_only_for_members(client, user, second_user):
    owner = auth_headers(second_user["access_token"])
    group = client.post(
        "/api/v1/groups", json={"name": "Harbour Ops", "privacy": "private"}, headers=owner
    ).json()
    client.post(f"/api/v1/groups/{group['id']}/posts", json={"body": "harbour lock code changed"}, headers=owner)

    assert _search(client, user, q="lock code", type="posts")["posts"] == []
    member = register_user(client)
    member_headers = auth_headers(member["access_token"])
    # membership is by invite only in a private group, so the owner adds them directly
    request = client.post(f"/api/v1/groups/{group['id']}/join", json={}, headers=member_headers).json()
    client.post(f"/api/v1/groups/{group['id']}/requests/{request['request_id']}/approve", headers=owner)
    assert _search(client, member, q="lock code", type="posts")["posts"]
