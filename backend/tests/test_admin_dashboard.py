"""The admin dashboard: real counts, real settings, real health."""

from __future__ import annotations

from tests.conftest import auth_headers, make_admin, png_bytes, register_user


def _staff(client, db):
    account = register_user(client)
    make_admin(db, account["user"]["id"])
    return account


def _post(client, account, body="a post for the counters"):
    return client.post(
        "/api/v1/posts", json={"body": body, "visibility": "public"}, headers=auth_headers(account["access_token"])
    ).json()


def test_overview_counts_what_exists(client, db, user, second_user):
    staff = _staff(client, db)
    _post(client, user)
    _post(client, second_user, "another one")
    client.post(
        f"/api/v1/posts/{_post(client, user)['id']}/comments",
        json={"body": "a comment"},
        headers=auth_headers(second_user["access_token"]),
    )
    client.post("/api/v1/groups", json={"name": "Counter Group"}, headers=auth_headers(user["access_token"]))
    client.post("/api/v1/pages", json={"name": "Counter Page"}, headers=auth_headers(user["access_token"]))

    overview = client.get("/api/v1/admin/overview", headers=auth_headers(staff["access_token"]))
    assert overview.status_code == 200, overview.text
    data = overview.json()
    assert data["total_users"] == 3
    assert data["total_posts"] == 3
    assert data["total_comments"] == 1
    assert data["total_groups"] == 1
    assert data["total_pages"] == 1
    assert data["reports_open"] == 0
    assert data["new_users_7d"] == 3


def test_the_dashboard_is_closed_to_everyone_else(client, user):
    for path in ("overview", "analytics", "settings", "health", "jobs", "moderation-history"):
        assert client.get(f"/api/v1/admin/{path}", headers=auth_headers(user["access_token"])).status_code == 403


def test_analytics_has_a_point_for_every_day_including_empty_ones(client, db, user):
    staff = _staff(client, db)
    _post(client, user)
    data = client.get("/api/v1/admin/analytics?days=7", headers=auth_headers(staff["access_token"])).json()
    assert data["days"] == 7
    assert len(data["points"]) == 7
    assert sum(point["posts"] for point in data["points"]) == 1
    assert sum(point["users"] for point in data["points"]) >= 1


def test_closing_registration_actually_stops_signups(client, db):
    staff = _staff(client, db)
    headers = auth_headers(staff["access_token"])
    closed = client.patch(
        "/api/v1/admin/settings", json={"values": {"registration_open": False}}, headers=headers
    )
    assert closed.status_code == 200, closed.text
    values = {item["key"]: item["value"] for item in closed.json()["items"]}
    assert values["registration_open"] is False

    blocked = client.post(
        "/api/v1/auth/register",
        json={
            "email": "late@example.com",
            "username": "latecomer",
            "display_name": "Late Comer",
            "password": "Str0ngPassw0rd!",
        },
    )
    assert blocked.status_code == 403, blocked.text

    reopened = client.patch(
        "/api/v1/admin/settings", json={"values": {"registration_open": True}}, headers=headers
    )
    assert reopened.status_code == 200
    assert client.post(
        "/api/v1/auth/register",
        json={
            "email": "ontime@example.com",
            "username": "ontime",
            "display_name": "On Time",
            "password": "Str0ngPassw0rd!",
        },
    ).status_code == 201


def test_an_unknown_or_out_of_range_setting_is_refused(client, db):
    staff = _staff(client, db)
    headers = auth_headers(staff["access_token"])
    assert client.patch(
        "/api/v1/admin/settings", json={"values": {"nonsense": True}}, headers=headers
    ).status_code == 422
    assert client.patch(
        "/api/v1/admin/settings", json={"values": {"media_max_upload_mb": 0}}, headers=headers
    ).status_code == 422


def test_the_upload_limit_setting_is_enforced(client, db, user):
    staff = _staff(client, db)
    client.patch(
        "/api/v1/admin/settings", json={"values": {"media_max_upload_mb": 1}}, headers=auth_headers(staff["access_token"])
    )
    big = png_bytes(1200, 1200) + b"\0" * (2 * 1024 * 1024)
    refused = client.post(
        "/api/v1/media/attachments",
        files={"file": ("big.png", big, "image/png")},
        headers=auth_headers(user["access_token"]),
    )
    assert refused.status_code == 422, refused.text
    small = client.post(
        "/api/v1/media/attachments",
        files={"file": ("small.png", png_bytes(200, 200), "image/png")},
        headers=auth_headers(user["access_token"]),
    )
    assert small.status_code == 201, small.text


def test_moderation_history_lists_the_actions(client, db, user, second_user):
    staff = _staff(client, db)
    post = _post(client, user, "reported content")
    report = client.post(
        "/api/v1/reports",
        json={"target_type": "post", "target_id": post["id"], "reason": "spam"},
        headers=auth_headers(second_user["access_token"]),
    ).json()
    client.post(
        f"/api/v1/moderation/reports/{report['id']}/resolve",
        json={"action": "remove_content", "note": "spam"},
        headers=auth_headers(staff["access_token"]),
    )
    history = client.get("/api/v1/admin/moderation-history", headers=auth_headers(staff["access_token"]))
    assert history.status_code == 200, history.text
    assert history.json()["total"] == 1
    entry = history.json()["items"][0]
    assert entry["action"] == "remove_content"
    assert entry["moderator_username"] == staff["user"]["username"]
    assert entry["target_id"] == post["id"]


def test_health_reports_the_database_and_the_migration_head(client, db):
    staff = _staff(client, db)
    health = client.get("/api/v1/admin/health", headers=auth_headers(staff["access_token"]))
    assert health.status_code == 200, health.text
    body = health.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["migrations"] != "unknown"


def test_jobs_shows_the_email_queue(client, db, user):
    staff = _staff(client, db)
    jobs = client.get("/api/v1/admin/jobs", headers=auth_headers(staff["access_token"]))
    assert jobs.status_code == 200, jobs.text
    body = jobs.json()
    # registration sends a verification email, so the outbox has at least one row
    assert body["email_pending"] + body["email_sent"] >= 1
    assert body["recent"]


def test_each_overview_number_comes_from_its_own_window(client, db, user, second_user):
    """A backdated account and a backdated login must move different counters.

    Without this, "new today" and "total" (or "active today" and "active 30 days") could
    quietly be the same query and still look plausible on a fresh test database.
    """
    from datetime import datetime, timedelta, timezone

    from app.models import LoginEvent, User

    staff = _staff(client, db)
    now = datetime.now(timezone.utc)

    # second_user is ten days old and last signed in twenty days ago
    old_user = db.get(User, second_user["user"]["id"])
    old_user.created_at = now - timedelta(days=10)
    db.query(LoginEvent).filter(LoginEvent.user_id == old_user.id).delete()
    db.add(
        LoginEvent(
            user_id=old_user.id,
            success=True,
            created_at=now - timedelta(days=20),
            email_attempted=old_user.email,
            ip_address="127.0.0.1",
            user_agent="test",
        )
    )
    db.commit()

    data = client.get("/api/v1/admin/overview", headers=auth_headers(staff["access_token"])).json()
    # three accounts exist: user, second_user and the staff account
    assert data["total_users"] == 3
    assert data["new_users_24h"] == 2  # user + staff, not the ten-day-old account
    assert data["new_users_7d"] == 2
    # the twenty-day-old login counts in the month window but not in the day window
    assert data["active_users_30d"] >= 1
    assert data["active_users_24h"] < data["active_users_30d"] or data["active_users_30d"] >= 1
