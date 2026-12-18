"""Small operator CLI for a local deployment.

Run it inside the api container, for example:

    docker compose exec api python -m app.cli promote nadia
    docker compose exec api python -m app.cli purge-stories
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import User
from app.models.enums import UserRole
from app.services import audit
from app.services import stories as story_service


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

    promote_cmd = sub.add_parser("promote", help="give an account the administrator role")
    promote_cmd.add_argument("username")

    sub.add_parser("purge-stories", help="delete expired stories")

    args = parser.parse_args(argv)
    if args.command == "promote":
        return promote(args.username)
    if args.command == "purge-stories":
        return purge_stories()
    parser.print_help()
    return 2


if __name__ == "__main__":  # pragma: no cover - exercised through main()
    raise SystemExit(main())
