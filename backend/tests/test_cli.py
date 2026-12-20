"""The operator CLI: promote an account, purge expired stories."""

from __future__ import annotations

import uuid

from sqlalchemy import select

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


def test_create_admin_makes_a_verified_administrator(client, db, capsys):
    from app.models import User

    assert cli.main(["create-admin", "--email", "boss@example.com", "--username", "boss",
                     "--password", "Str0ngPassw0rd!", "--display-name", "The Boss"]) == 0
    out = capsys.readouterr().out
    assert "Administrator boss created" in out
    assert "Str0ngPassw0rd!" not in out  # the password is never echoed

    row = db.scalar(select(User).where(User.username == "boss"))
    db.refresh(row)
    assert row.role.value == "admin"
    assert row.email_verified is True

    # The account can sign in straight away, without a verification mail.
    signed_in = client.post("/api/v1/auth/login", json={"email": "boss@example.com", "password": "Str0ngPassw0rd!"})
    assert signed_in.status_code == 200, signed_in.text


def test_create_admin_promotes_an_existing_account_instead_of_duplicating_it(client, db, user, capsys):
    assert cli.main(["create-admin", "--email", user["user"]["email"], "--username", "ignored",
                     "--password", "Str0ngPassw0rd!"]) == 0
    assert "now an administrator" in capsys.readouterr().out
    from app.models import User

    row = db.get(User, uuid.UUID(user["user"]["id"]))
    db.refresh(row)
    assert row.role.value == "admin"


def test_create_admin_refuses_a_weak_password(capsys):
    assert cli.main(["create-admin", "--email", "weak@example.com", "--username", "weak",
                     "--password", "short"]) == 2
    assert "Password rejected" in capsys.readouterr().err


def test_create_admin_refuses_an_address_the_sign_in_screen_would_refuse(capsys):
    """A .local address cannot sign in, so it must not become an administrator either."""
    assert cli.main(["create-admin", "--email", "boss@bsocial.local", "--username", "boss2",
                     "--password", "Str0ngPassw0rd!"]) == 2
    assert "Email rejected" in capsys.readouterr().err


def test_create_admin_reports_a_taken_username_instead_of_crashing(client, user, capsys):
    """A fresh email with somebody else's username must be a sentence, not a traceback."""
    code = cli.main(["create-admin", "--email", "new-boss@example.com",
                     "--username", user["user"]["username"], "--password", "Str0ngPassw0rd!"])
    assert code == 1
    assert "already belongs to" in capsys.readouterr().err
