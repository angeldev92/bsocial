"""Small operator CLI for a local deployment.

Run it inside the api container, for example:

    docker compose exec api python -m app.cli create-admin --email you@example.com --username you
    docker compose exec api python -m app.cli promote nadia
    docker compose exec api python -m app.cli purge-stories
"""

from __future__ import annotations

import argparse
import sys

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.security import hash_password, validate_password_strength
from app.db.session import SessionLocal
from app.models import Profile, User, UserSettings
from app.models.enums import UserRole
from app.services import audit
from app.services import auth as auth_service
from app.services import stories as story_service


def create_admin(email: str, username: str, password: str, display_name: str | None = None) -> int:
    """Create the first administrator account, already verified.

    This is the door that exists before anybody can sign in: it does not need
    registration to be open, it does not send mail, and it never prints the password
    back. Run it again with the same email and it promotes that account instead of
    creating a second one, so a half-finished setup is easy to finish.
    """
    db = SessionLocal()
    try:
        # The same address rules the sign-in endpoint applies: an address it would
        # refuse must not become an administrator nobody can sign in as.
        try:
            email_address = str(TypeAdapter(EmailStr).validate_python(email.strip()))
        except ValidationError:
            print(f"Email rejected: {email!r} is not an address the sign-in screen accepts", file=sys.stderr)
            return 2
        email_address = auth_service.normalize_email(email_address)
        username = username.strip().lower()
        existing = auth_service.get_user_by_email(db, email_address)
        if existing is not None:
            if existing.role == UserRole.ADMIN:
                print(f"{existing.username} is already an administrator")
                return 0
            existing.role = UserRole.ADMIN
            existing.email_verified_at = existing.email_verified_at or auth_service.utcnow()
            audit.record(db, action="admin.created_by_cli", actor_id=None, target_type="user", target_id=existing.id)
            db.commit()
            print(f"{existing.username} already had an account and is now an administrator")
            return 0

        taken = auth_service.get_user_by_username(db, username)
        if taken is not None:
            print(
                f"The username {username!r} already belongs to {taken.email}. "
                "Pick another username, or run the command with that account's email to promote it.",
                file=sys.stderr,
            )
            return 1

        try:
            validate_password_strength(password)
        except Exception as exc:  # noqa: BLE001 - the reason is the whole message
            print(f"Password rejected: {exc}", file=sys.stderr)
            return 2

        user = User(
            email=email_address,
            username=username,
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
            email_verified_at=auth_service.utcnow(),
        )
        user.profile = Profile(display_name=display_name or username)
        user.settings = UserSettings()
        db.add(user)
        try:
            db.flush()
        except IntegrityError:
            # Two people running setup at the same time, or a row that appeared between
            # the checks above and here: say so instead of dumping a traceback.
            db.rollback()
            print("That email or username was taken while this command was running. Try again.", file=sys.stderr)
            return 1
        audit.record(db, action="admin.created_by_cli", actor_id=None, target_type="user", target_id=user.id)
        db.commit()
        print(f"Administrator {username} created. Sign in at {settings.public_base_url}/login")
        return 0
    finally:
        db.close()


def promote(username: str) -> int:
    """Give an existing account the administrator role."""
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.username == username.lower()))
        if user is None:
            print(f"No account named {username!r}", file=sys.stderr)
            return 1
        if user.role == UserRole.ADMIN:
            print(f"{username} is already an administrator")
            return 0
        user.role = UserRole.ADMIN
        audit.record(db, action="admin.promoted_by_cli", actor_id=None, target_type="user", target_id=user.id)
        db.commit()
        print(f"{username} is now an administrator")
        return 0
    finally:
        db.close()


def purge_stories() -> int:
    """Delete expired stories and their uploads."""
    db = SessionLocal()
    try:
        removed = story_service.purge_expired(db)
        db.commit()
        print(f"{removed} expired stories removed")
        return 0
    finally:
        db.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bsocial", description="Bsocial operator commands")
    sub = parser.add_subparsers(dest="command", required=True)

    create_cmd = sub.add_parser("create-admin", help="create the first administrator account")
    create_cmd.add_argument("--email", required=True)
    create_cmd.add_argument("--username", required=True)
    create_cmd.add_argument("--password", default=None, help="omit to be asked, so it stays out of your shell history")
    create_cmd.add_argument("--display-name", default=None)

    promote_cmd = sub.add_parser("promote", help="give an account the administrator role")
    promote_cmd.add_argument("username")

    sub.add_parser("purge-stories", help="delete expired stories")

    args = parser.parse_args(argv)
    if args.command == "create-admin":
        password = args.password
        if password is None:
            import getpass

            password = getpass.getpass("Password for the administrator: ")
            if password != getpass.getpass("Repeat it: "):
                print("The two passwords do not match", file=sys.stderr)
                return 2
        return create_admin(args.email, args.username, password, args.display_name)
    if args.command == "promote":
        return promote(args.username)
    if args.command == "purge-stories":
        return purge_stories()
    parser.print_help()
    return 2


if __name__ == "__main__":  # pragma: no cover - exercised through main()
    raise SystemExit(main())
