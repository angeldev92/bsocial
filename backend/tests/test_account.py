"""Profiles, settings, media uploads, export and account lifecycle."""

from __future__ import annotations

from sqlalchemy import select

from app.models import MediaFile
from tests.conftest import auth_headers, png_bytes, register_user


def test_get_me_returns_profile_and_settings(client, user):
    response = client.get("/api/v1/me", headers=auth_headers(user["access_token"]))
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == user["_payload"]["email"]
    assert body["role"] == "user"
    assert body["settings"]["theme"] == "bsocial-dark"
    assert body["settings"]["language"] == "en"
    assert body["profile"]["visibility"] == "public"


def test_update_profile_fields(client, user):
    response = client.patch(
        "/api/v1/me/profile",
        json={
            "display_name": "  Nadia  Hassan ",
            "bio": "Building things on the web.",
            "location": "Alexandria, Egypt",
            "website": "https://example.com/nadia",
            "birthday": "1994-05-02",
            "birthday_visibility": "private",
        },
        headers=auth_headers(user["access_token"]),
    )
    assert response.status_code == 200, response.text
    profile = response.json()["profile"]
    assert profile["display_name"] == "Nadia Hassan"
    assert profile["website"] == "https://example.com/nadia"
    assert profile["birthday"] == "1994-05-02"
    assert profile["birthday_visibility"] == "private"


def test_update_profile_rejects_future_birthday(client, user):
    response = client.patch(
        "/api/v1/me/profile", json={"birthday": "2999-01-01"}, headers=auth_headers(user["access_token"])
    )
    assert response.status_code == 422


def test_update_profile_rejects_bad_website(client, user):
    response = client.patch(
        "/api/v1/me/profile", json={"website": "not a url"}, headers=auth_headers(user["access_token"])
    )
    assert response.status_code == 422


def test_update_settings_persists(client, user):
    headers = auth_headers(user["access_token"])
    response = client.patch(
        "/api/v1/me/settings", json={"theme": "ember", "language": "ar", "reduced_motion": True}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["theme"] == "ember"
    assert response.json()["language"] == "ar"
    me = client.get("/api/v1/me", headers=headers).json()
    assert me["settings"]["theme"] == "ember"
    assert me["settings"]["reduced_motion"] is True


def test_avatar_upload_stores_processed_media(client, user, db):
    response = client.post(
        "/api/v1/me/avatar",
        files={"file": ("me.png", png_bytes(1200, 900), "image/png")},
        headers=auth_headers(user["access_token"]),
    )
    assert response.status_code == 200, response.text
    avatar = response.json()["profile"]["avatar"]
    assert avatar["width"] <= 512 and avatar["height"] <= 512
    assert avatar["url"].startswith("/api/v1/media/")
    db.expire_all()
    media = db.scalars(select(MediaFile)).all()
    assert len(media) == 1
    assert media[0].mime_type == "image/webp"

    served = client.get(avatar["url"])
    assert served.status_code == 200
    assert served.headers["content-type"] == "image/webp"
    thumb = client.get(avatar["url"] + "?variant=thumb")
    assert thumb.status_code == 200


def test_avatar_upload_rejects_non_image(client, user, db):
    response = client.post(
        "/api/v1/me/avatar",
        files={"file": ("evil.png", b"<?php echo 'x'; ?>", "image/png")},
        headers=auth_headers(user["access_token"]),
    )
    assert response.status_code == 422
    assert "Unsupported image format" in response.text
    db.expire_all()
    assert db.scalars(select(MediaFile)).all() == []


def test_avatar_replace_and_delete(client, user, db):
    headers = auth_headers(user["access_token"])
    first = client.post(
        "/api/v1/me/avatar", files={"file": ("a.png", png_bytes(), "image/png")}, headers=headers
    ).json()["profile"]["avatar"]["id"]
    second = client.post(
        "/api/v1/me/avatar", files={"file": ("b.png", png_bytes(colour=(10, 200, 90)), "image/png")}, headers=headers
    ).json()["profile"]["avatar"]["id"]
    assert first != second
    db.expire_all()
    old = db.get(MediaFile, first)
    assert old.deleted_at is not None
    assert client.get(f"/api/v1/media/{first}").status_code == 404

    removed = client.delete("/api/v1/me/avatar", headers=headers)
    assert removed.status_code == 200
    assert removed.json()["profile"]["avatar"] is None


def test_cover_upload_and_delete(client, user):
    headers = auth_headers(user["access_token"])
    response = client.post(
        "/api/v1/me/cover", files={"file": ("cover.png", png_bytes(2000, 800), "image/png")}, headers=headers
    )
    assert response.status_code == 200
    cover = response.json()["profile"]["cover"]
    assert cover["width"] <= 1600
    assert client.delete("/api/v1/me/cover", headers=headers).json()["profile"]["cover"] is None


def test_export_contains_account_data(client, user):
    response = client.get("/api/v1/me/export", headers=auth_headers(user["access_token"]))
    assert response.status_code == 200
    body = response.json()
    assert body["account"]["username"] == user["user"]["username"]
    assert "profile" in body and "settings" in body and "sessions" in body
    assert "password" not in str(body).lower().replace("password_changed", "")


def test_deactivate_then_login_reactivates(client):
    account = register_user(client, email="deact@example.com", username="deactuser")
    response = client.post(
        "/api/v1/me/deactivate", json={"password": account["password"]}, headers=auth_headers(account["access_token"])
    )
    assert response.status_code == 200
    assert client.get("/api/v1/me", headers=auth_headers(account["access_token"])).status_code == 401
    login = client.post("/api/v1/auth/login", json={"email": "deact@example.com", "password": account["password"]})
    assert login.status_code == 200
    assert login.json()["user"]["status"] == "active"


def test_delete_account_requires_username_confirmation(client):
    account = register_user(client, email="del@example.com", username="deluser")
    response = client.request(
        "DELETE",
        "/api/v1/me",
        json={"password": account["password"], "confirm": "wrong"},
        headers=auth_headers(account["access_token"]),
    )
    assert response.status_code == 422


def test_delete_account_anonymizes_and_blocks_login(client, db):
    from app.models import User

    account = register_user(client, email="gone@example.com", username="goneuser")
    response = client.request(
        "DELETE",
        "/api/v1/me",
        json={"password": account["password"], "confirm": "goneuser"},
        headers=auth_headers(account["access_token"]),
    )
    assert response.status_code == 200
    assert client.get("/api/v1/me", headers=auth_headers(account["access_token"])).status_code == 401
    login = client.post("/api/v1/auth/login", json={"email": "gone@example.com", "password": account["password"]})
    assert login.status_code == 401
    db.expire_all()
    row = db.get(User, account["user"]["id"])
    assert row.status == "deleted"
    assert row.username.startswith("deleted_")
    assert row.email.endswith("@deleted.bsocial.invalid")
    assert row.password_hash == "!"


def _picture(client, account, colour=(90, 140, 220)) -> str:
    response = client.post(
        "/api/v1/media/attachments",
        files={"file": ("me.png", png_bytes(colour=colour), "image/png")},
        headers=auth_headers(account["access_token"]),
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_profile_pictures_are_set_through_the_profile_patch(client, user):
    """avatar_id and cover_id used to be accepted and quietly dropped."""
    avatar_id = _picture(client, user)
    cover_id = _picture(client, user, colour=(200, 120, 60))

    response = client.patch(
        "/api/v1/me/profile",
        json={"avatar_id": avatar_id, "cover_id": cover_id},
        headers=auth_headers(user["access_token"]),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["avatar_url"]
    assert body["profile"]["cover"]["id"] == cover_id
    assert body["profile"]["cover"]["url"]


def test_a_profile_picture_has_to_be_your_own_image(client, user, second_user):
    theirs = _picture(client, second_user)

    response = client.patch(
        "/api/v1/me/profile",
        json={"avatar_id": theirs},
        headers=auth_headers(user["access_token"]),
    )

    assert response.status_code == 422
    assert "uploaded" in response.json()["error"]["message"]


def test_an_unknown_profile_field_is_refused_not_dropped(client, user):
    response = client.patch(
        "/api/v1/me/profile",
        json={"display_name": "Nadia", "avatar": "not-a-field"},
        headers=auth_headers(user["access_token"]),
    )

    assert response.status_code == 422
