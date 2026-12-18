"""The operator CLI: promote an account, purge expired stories."""

from __future__ import annotations

from app import cli


def test_promote_makes_an_account_admin(client, db, user):
    import uuid

    from app.models import User

    assert cli.main(["promote", user["user"]["username"]]) == 0
    db.expire_all()
    row = db.get(User, uuid.UUID(user["user"]["id"]))
    assert row.role.value == "admin"


def test_promote_reports_an_unknown_account(capsys):
    assert cli.main(["promote", "nobody-here"]) == 1
    assert "No account named" in capsys.readouterr().err


def test_promote_is_idempotent(client, user, capsys):
    assert cli.main(["promote", user["user"]["username"]]) == 0
    capsys.readouterr()
    assert cli.main(["promote", user["user"]["username"]]) == 0
    assert "already an administrator" in capsys.readouterr().out


def test_purge_stories_removes_expired_rows(client, db, user):
    from datetime import datetime, timedelta, timezone

    from app.models import Story

    created = client.post(
        "/api/v1/stories", json={"body": "short lived"}, headers={"authorization": f"Bearer {user['access_token']}"}
    ).json()
    story = db.get(Story, created["id"])
    story.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db.commit()

    assert cli.main(["purge-stories"]) == 0
    db.expire_all()
    assert db.get(Story, created["id"]).deleted_at is not None
