"""Stories: creation, the tray, expiry and who may see or measure them."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tests.conftest import auth_headers, png_bytes, register_user


def _story(client, account, **payload):
    return client.post("/api/v1/stories", json=payload, headers=auth_headers(account["access_token"]))


def _tray(client, account) -> dict:
    return client.get("/api/v1/stories", headers=auth_headers(account["access_token"])).json()


def test_text_story_appears_in_the_author_tray(client, user):
    created = _story(client, user, body="  First story  ")
    assert created.status_code == 201, created.text
    story = created.json()
    assert story["body"] == "First story"
    assert story["is_mine"] is True
    assert story["expires_at"] > story["created_at"]

    tray = _tray(client, user)
    assert len(tray["items"]) == 1
    assert tray["items"][0]["stories"][0]["id"] == story["id"]


def test_story_needs_some_content(client, user):
    assert _story(client, user, body="   ").status_code == 422


def test_story_rejects_someone_elses_media(client, user, second_user):
    upload = client.post(
        "/api/v1/media/attachments",
        files={"file": ("a.png", png_bytes(), "image/png")},
        headers=auth_headers(second_user["access_token"]),
    )
    media_id = upload.json()["id"]
    response = _story(client, user, media_id=media_id)
    assert response.status_code == 422


def test_media_story_is_served(client, user):
    upload = client.post(
        "/api/v1/media/attachments",
        files={"file": ("a.png", png_bytes(), "image/png")},
        headers=auth_headers(user["access_token"]),
    )
    media_id = upload.json()["id"]
    story = _story(client, user, media_id=media_id, body="sunset").json()
    assert story["media"]["id"] == media_id


def test_expired_story_disappears(client, db, user):
    story = _story(client, user, body="gone soon").json()
    from app.models import Story

    row = db.get(Story, story["id"])
    row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()

    assert _tray(client, user)["items"] == []
    assert client.get(f"/api/v1/stories/{story['id']}", headers=auth_headers(user["access_token"])).status_code == 404


def test_private_account_story_is_hidden_from_strangers(client, user, second_user):
    _story(client, user, body="private me")
    client.patch("/api/v1/me/profile", json={"visibility": "private"}, headers=auth_headers(user["access_token"]))

    stranger = register_user(client, display_name="Stranger")
    client.post(f"/api/v1/users/{user['user']['username']}/follow", headers=auth_headers(stranger["access_token"]))
    assert _tray(client, stranger)["items"] == []


def test_blocked_account_cannot_see_a_story(client, user, second_user):
    story = _story(client, user, body="blocked").json()
    client.post(f"/api/v1/users/{user['user']['username']}/block", headers=auth_headers(second_user["access_token"]))
    response = client.get(f"/api/v1/stories/{story['id']}", headers=auth_headers(second_user["access_token"]))
    assert response.status_code == 404


def test_followed_author_story_shows_in_the_tray(client, user, second_user):
    _story(client, second_user, body="hello followers")
    client.post(
        f"/api/v1/users/{second_user['user']['username']}/follow", headers=auth_headers(user["access_token"])
    )
    tray = _tray(client, user)
    assert [item["author"]["username"] for item in tray["items"]] == [second_user["user"]["username"]]


def test_view_is_recorded_once_and_only_for_the_author(client, user, second_user):
    story = _story(client, user, body="look at me").json()
    headers = auth_headers(second_user["access_token"])
    assert client.post(f"/api/v1/stories/{story['id']}/view", headers=headers).status_code == 200
    assert client.post(f"/api/v1/stories/{story['id']}/view", headers=headers).status_code == 200

    viewers = client.get(f"/api/v1/stories/{story['id']}/viewers", headers=auth_headers(user["access_token"]))
    assert viewers.status_code == 200
    assert viewers.json()["total"] == 1
    assert viewers.json()["items"][0]["user"]["username"] == second_user["user"]["username"]

    # The viewer cannot read the author's viewer list.
    denied = client.get(f"/api/v1/stories/{story['id']}/viewers", headers=headers)
    assert denied.status_code == 403


def test_author_view_is_not_counted(client, user):
    story = _story(client, user, body="mine").json()
    client.post(f"/api/v1/stories/{story['id']}/view", headers=auth_headers(user["access_token"]))
    viewers = client.get(f"/api/v1/stories/{story['id']}/viewers", headers=auth_headers(user["access_token"]))
    assert viewers.json()["total"] == 0


def test_only_the_author_can_delete_a_story(client, user, second_user):
    story = _story(client, user, body="delete me").json()
    assert (
        client.delete(f"/api/v1/stories/{story['id']}", headers=auth_headers(second_user["access_token"])).status_code
        == 404
    )
    assert client.delete(f"/api/v1/stories/{story['id']}", headers=auth_headers(user["access_token"])).status_code == 200
    assert _tray(client, user)["items"] == []


def test_story_endpoints_require_authentication(client):
    assert client.get("/api/v1/stories").status_code == 401
    assert client.post("/api/v1/stories", json={"body": "x"}).status_code == 401
