"""A file is exactly as private as the thing it belongs to.

These are the synthetic checks for a page's story picture: the entitlement is the story's
own viewing rule, and a restricted response is never publicly cacheable.
"""

from __future__ import annotations

from tests.conftest import auth_headers, png_bytes, register_user


def _page(client, account, name: str = "Nile Coffee Roasters") -> dict:
    created = client.post(
        "/api/v1/pages",
        json={"name": name, "category": "business"},
        headers=auth_headers(account["access_token"]),
    )
    assert created.status_code == 201, created.text
    return created.json()


def _set_privacy(client, account, page_id, privacy: str) -> None:
    changed = client.patch(
        f"/api/v1/pages/{page_id}",
        json={"privacy": privacy},
        headers=auth_headers(account["access_token"]),
    )
    assert changed.status_code == 200, changed.text


def _follow(client, account, page_id) -> None:
    followed = client.post(f"/api/v1/pages/{page_id}/follow", headers=auth_headers(account["access_token"]))
    assert followed.status_code == 200, followed.text


def _unfollow(client, account, page_id) -> None:
    left = client.delete(f"/api/v1/pages/{page_id}/follow", headers=auth_headers(account["access_token"]))
    assert left.status_code == 200, left.text


def _story_with_a_picture(client, account, page_id) -> dict:
    uploaded = client.post(
        "/api/v1/media/attachments",
        files={"file": ("shop.png", png_bytes(), "image/png")},
        headers=auth_headers(account["access_token"]),
    )
    assert uploaded.status_code == 201, uploaded.text
    media = uploaded.json()
    story = client.post(
        f"/api/v1/pages/{page_id}/stories",
        json={"body": "Behind the counter", "media_id": media["id"]},
        headers=auth_headers(account["access_token"]),
    )
    assert story.status_code == 201, story.text
    return media


def _media(client, media_id, account=None):
    headers = auth_headers(account["access_token"]) if account is not None else {}
    return client.get(f"/api/v1/media/{media_id}", headers=headers)


def _stranger(client) -> dict:
    return register_user(client, display_name="A Stranger")


def test_a_followers_page_story_picture_is_only_for_its_followers(client, user, second_user):
    page = _page(client, user)
    _set_privacy(client, user, page["id"], "followers")
    media = _story_with_a_picture(client, user, page["id"])
    _follow(client, second_user, page["id"])
    stranger = _stranger(client)

    # The team and a follower get the picture.
    assert _media(client, media["id"], user).status_code == 200
    assert _media(client, media["id"], second_user).status_code == 200

    # An unrelated account and a signed-out visitor do not.
    assert _media(client, media["id"], stranger).status_code == 404
    assert _media(client, media["id"]).status_code == 404


def test_the_refusal_holds_after_unfollowing_and_after_the_audience_changes(client, user, second_user):
    page = _page(client, user)
    _set_privacy(client, user, page["id"], "followers")
    media = _story_with_a_picture(client, user, page["id"])
    _follow(client, second_user, page["id"])
    stranger = _stranger(client)
    assert _media(client, media["id"], second_user).status_code == 200

    # A follower who leaves stops being entitled, immediately.
    _unfollow(client, second_user, page["id"])
    assert _media(client, media["id"], second_user).status_code == 404

    # Opening the page up lets anyone read it, and closing it again takes that back.
    _set_privacy(client, user, page["id"], "public")
    assert _media(client, media["id"], stranger).status_code == 200
    _set_privacy(client, user, page["id"], "followers")
    assert _media(client, media["id"], stranger).status_code == 404


def test_a_restricted_response_is_never_publicly_cacheable(client, user, second_user):
    page = _page(client, user)
    _set_privacy(client, user, page["id"], "followers")
    media = _story_with_a_picture(client, user, page["id"])
    _follow(client, second_user, page["id"])

    served = _media(client, media["id"], second_user)
    assert served.status_code == 200
    cache_control = served.headers["cache-control"]
    assert "private" in cache_control
    assert "no-store" in cache_control
    assert "public" not in cache_control


def test_a_public_page_story_picture_is_readable_but_still_not_publicly_cacheable(client, user):
    page = _page(client, user)
    media = _story_with_a_picture(client, user, page["id"])

    # A public page's story is readable by anyone, so its picture is too...
    anonymous = _media(client, media["id"])
    assert anonymous.status_code == 200
    # ...but a story expires and is scoped to an audience, so nothing caches it in public.
    assert "public" not in anonymous.headers["cache-control"]
    assert "no-store" in anonymous.headers["cache-control"]
