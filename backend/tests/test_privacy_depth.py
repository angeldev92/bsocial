"""The privacy controls that are new in the settings screen, and what each one really does.

Every test drives the product through its own HTTP surface: the switch is flipped with
PATCH /me/settings and the consequence is then observed from another account. A control
that is stored but not enforced would fail here.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from tests.conftest import auth_headers, befriend, make_admin, register_user


def _set(client, account, **settings) -> None:
    response = client.patch("/api/v1/me/settings", json=settings, headers=auth_headers(account["access_token"]))
    assert response.status_code == 200, response.text


def _post(client, account, **extra) -> dict:
    response = client.post(
        "/api/v1/posts",
        json={"body": "a post worth commenting on", "visibility": "public", **extra},
        headers=auth_headers(account["access_token"]),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _comment(client, account, post_id: str, body: str = "hello"):
    return client.post(
        f"/api/v1/posts/{post_id}/comments", json={"body": body}, headers=auth_headers(account["access_token"])
    )


def _follow(client, follower, target) -> None:
    response = client.post(
        f"/api/v1/users/{target['user']['username']}/follow", headers=auth_headers(follower["access_token"])
    )
    assert response.status_code in (200, 201), response.text


def _verify(db, account) -> None:
    from app.models import User

    row = db.get(User, account["user"]["id"])
    row.email_verified_at = datetime.now(timezone.utc)
    db.commit()


# --------------------------------------------------------------- comments


def test_comments_can_be_closed_on_a_personal_post(client, user, second_user):
    post = _post(client, user)
    _set(client, user, who_can_comment="nobody")

    refused = _comment(client, second_user, post["id"])
    assert refused.status_code == 403, refused.text
    assert "comments off" in refused.text

    # The author is never locked out of their own post, and the post stays readable.
    assert _comment(client, user, post["id"]).status_code == 201
    assert client.get(f"/api/v1/posts/{post['id']}", headers=auth_headers(second_user["access_token"])).status_code == 200

    _set(client, user, who_can_comment="everyone")
    assert _comment(client, second_user, post["id"]).status_code == 201


def test_comments_can_be_limited_to_followers(client, user, second_user):
    post = _post(client, user)
    _set(client, user, who_can_comment="followers")

    refused = _comment(client, second_user, post["id"])
    assert refused.status_code == 403, refused.text
    assert "followers" in refused.text

    _follow(client, second_user, user)
    assert _comment(client, second_user, post["id"]).status_code == 201


def test_a_group_post_answers_to_its_group_not_to_the_author_settings(client, user, second_user, db):
    group = client.post(
        "/api/v1/groups",
        json={"name": "Privacy Test Group", "slug": "privacy-test-group", "visibility": "public"},
        headers=auth_headers(user["access_token"]),
    )
    assert group.status_code == 201, group.text
    group_id = group.json()["id"]
    joined = client.post(
        f"/api/v1/groups/{group_id}/join", json={}, headers=auth_headers(second_user["access_token"])
    )
    assert joined.status_code in (200, 201), joined.text
    posted = client.post(
        f"/api/v1/groups/{group_id}/posts",
        json={"body": "group post"},
        headers=auth_headers(user["access_token"]),
    )
    assert posted.status_code == 201, posted.text
    post_id = posted.json()["items"][0]["id"]

    _set(client, user, who_can_comment="nobody")
    allowed = _comment(client, second_user, post_id)
    assert allowed.status_code == 201, allowed.text


# --------------------------------------------------------------- friends list


def test_a_friend_list_can_be_kept_private(client, user, second_user, db):
    third = register_user(client, display_name="Third Person")
    befriend(client, user, second_user)

    _set(client, user, who_can_see_friends="only_me")
    stranger_view = client.get(
        f"/api/v1/friends/{user['user']['username']}", headers=auth_headers(third["access_token"])
    )
    assert stranger_view.status_code == 200
    assert stranger_view.json()["items"] == []
    assert stranger_view.json()["total"] == 0

    # "Only me" means only the owner, so even a friend gets an empty list.
    friend_view = client.get(
        f"/api/v1/friends/{user['user']['username']}", headers=auth_headers(second_user["access_token"])
    )
    assert friend_view.json()["items"] == []

    owner_view = client.get(f"/api/v1/friends/{user['user']['username']}", headers=auth_headers(user["access_token"]))
    assert owner_view.json()["total"] == 1


def test_a_friend_list_can_be_limited_to_friends(client, user, second_user):
    third = register_user(client, display_name="Third Person")
    befriend(client, user, second_user)
    _set(client, user, who_can_see_friends="friends")

    stranger = client.get(f"/api/v1/friends/{user['user']['username']}", headers=auth_headers(third["access_token"]))
    assert stranger.json()["total"] == 0
    friend = client.get(
        f"/api/v1/friends/{user['user']['username']}", headers=auth_headers(second_user["access_token"])
    )
    assert friend.json()["total"] == 1


# --------------------------------------------------------------- discovery


def test_an_account_can_opt_out_of_search_and_the_directory(client, user, second_user, db):
    _set(client, user, discoverable=False)
    handle = user["user"]["username"]

    found = client.get("/api/v1/search", params={"q": handle, "section": "people"}, headers=auth_headers(second_user["access_token"]))
    assert found.status_code == 200, found.text
    assert found.json()["people"] == []

    directory = client.get("/api/v1/users", params={"q": handle}, headers=auth_headers(second_user["access_token"]))
    assert directory.json()["items"] == []

    # The profile itself still opens: opting out of discovery is not hiding the account.
    assert client.get(f"/api/v1/users/{handle}", headers=auth_headers(second_user["access_token"])).status_code == 200

    # The owner finds themselves, and so does an administrator who has to moderate.
    own = client.get("/api/v1/search", params={"q": handle, "section": "people"}, headers=auth_headers(user["access_token"]))
    assert [item["username"] for item in own.json()["people"]] == [handle]
    make_admin(db, second_user["user"]["id"])
    staff = client.get("/api/v1/search", params={"q": handle, "section": "people"}, headers=auth_headers(second_user["access_token"]))
    assert [item["username"] for item in staff.json()["people"]] == [handle]


# --------------------------------------------------------------- activity


def test_activity_is_reported_and_can_be_switched_off(client, user, second_user):
    handle = user["user"]["username"]
    # A request from the account itself is what marks it active.
    client.get("/api/v1/me", headers=auth_headers(user["access_token"]))

    seen = client.get(f"/api/v1/users/{handle}/activity", headers=auth_headers(second_user["access_token"]))
    assert seen.status_code == 200, seen.text
    body = seen.json()
    assert body["visible"] is True
    assert body["active_now"] is True
    assert body["last_active_at"] is not None

    _set(client, user, show_activity_status=False)
    hidden = client.get(f"/api/v1/users/{handle}/activity", headers=auth_headers(second_user["access_token"]))
    assert hidden.json() == {"visible": False, "active_now": False, "last_active_at": None}

    # The owner still sees their own status, so the switch is not a blind spot for them.
    own = client.get(f"/api/v1/users/{handle}/activity", headers=auth_headers(user["access_token"]))
    assert own.json()["visible"] is True


# --------------------------------------------------------------- email


def _notification_mails(db, address: str) -> list:
    """Notification mail only: the verification mail from registration is not one."""
    from app.models import EmailOutbox

    rows = db.scalars(
        select(EmailOutbox).where(EmailOutbox.to_address == address).order_by(EmailOutbox.created_at.asc())
    )
    return [row for row in rows if row.subject.startswith("Bsocial: someone")]


def test_notification_email_needs_both_the_master_switch_and_the_type_switch(client, user, second_user, db):
    _verify(db, user)
    post = _post(client, user)
    _comment(client, second_user, post["id"], "first")

    # Default: in-app only, no email.
    assert _notification_mails(db, user["user"]["email"]) == []

    # The per-type switch alone is not enough while the account-wide switch is off.
    _set(client, user, email_notifications=False)
    switched = client.patch(
        "/api/v1/notifications/preferences/comment",
        json={"email": True},
        headers=auth_headers(user["access_token"]),
    )
    assert switched.status_code == 200, switched.text
    _comment(client, second_user, post["id"], "second")
    assert _notification_mails(db, user["user"]["email"]) == []

    # Both on: the next comment is mailed, and the body names the link.
    _set(client, user, email_notifications=True)
    _comment(client, second_user, post["id"], "third")
    mails = _notification_mails(db, user["user"]["email"])
    assert len(mails) == 1
    assert "commented on your post" in mails[0].subject
    assert f"/p/{post['id']}" in mails[0].body

    # Turning the type back off stops the mail again.
    client.patch(
        "/api/v1/notifications/preferences/comment",
        json={"email": False},
        headers=auth_headers(user["access_token"]),
    )
    _comment(client, second_user, post["id"], "fourth")
    assert len(_notification_mails(db, user["user"]["email"])) == 1


def test_an_unverified_account_is_never_emailed_notifications(client, user, second_user, db):
    post = _post(client, user)
    _set(client, user, email_notifications=True)
    client.patch(
        "/api/v1/notifications/preferences/comment",
        json={"email": True},
        headers=auth_headers(user["access_token"]),
    )
    _comment(client, second_user, post["id"])
    assert _notification_mails(db, user["user"]["email"]) == []


# --------------------------------------------------------------- validation


def test_settings_reject_values_that_are_not_on_the_list(client, user):
    for patch in (
        {"who_can_comment": "some-people"},
        {"who_can_see_friends": "strangers"},
    ):
        response = client.patch("/api/v1/me/settings", json=patch, headers=auth_headers(user["access_token"]))
        assert response.status_code == 422, (patch, response.text)


def test_settings_round_trip_and_land_in_the_export(client, user):
    _set(client, user, who_can_comment="followers", who_can_see_friends="only_me", discoverable=False)
    me = client.get("/api/v1/me", headers=auth_headers(user["access_token"])).json()
    assert me["settings"]["who_can_comment"] == "followers"
    assert me["settings"]["who_can_see_friends"] == "only_me"
    assert me["settings"]["discoverable"] is False

    export = client.get("/api/v1/me/export", headers=auth_headers(user["access_token"])).json()
    assert export["settings"]["who_can_comment"] == "followers"
    assert export["settings"]["who_can_see_friends"] == "only_me"
    assert export["settings"]["discoverable"] is False
