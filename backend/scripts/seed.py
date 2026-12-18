"""Seed the database with an administrator account (and optional demo users).

Usage:
    python -m scripts.seed --admin-email you@example.com --admin-password 'Str0ngPassw0rd!'
    python -m scripts.seed --admin-email ... --demo-users 3

Seed data exists to bootstrap a fresh install. It never substitutes for a
feature: every seeded account is a real account with real credentials.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Profile, User, UserSettings
from app.models.enums import UserRole


def create_user(db, email: str, username: str, display_name: str, password: str, role: UserRole) -> User:
    user = User(email=email.lower(), username=username.lower(), password_hash=hash_password(password), role=role)
    user.profile = Profile(display_name=display_name)
    user.settings = UserSettings()
    db.add(user)
    db.flush()
    return user


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed Bsocial with an admin account")
    parser.add_argument("--admin-email", required=True)
    parser.add_argument("--admin-password", required=True)
    parser.add_argument("--admin-username", default="admin")
    parser.add_argument("--demo-users", type=int, default=0)
    args = parser.parse_args()

    db = SessionLocal()
    try:
        existing = db.scalar(select(User).where(User.email == args.admin_email.lower()))
        if existing:
            existing.role = UserRole.ADMIN
            print(f"admin role granted to existing account {existing.username}")
        else:
            admin = create_user(
                db, args.admin_email, args.admin_username, "Bsocial Admin", args.admin_password, UserRole.ADMIN
            )
            print(f"created admin {admin.username} <{admin.email}>")
        for index in range(args.demo_users):
            username = f"demo{index + 1}"
            if db.scalar(select(User).where(User.username == username)):
                continue
            create_user(db, f"{username}@example.com", username, f"Demo User {index + 1}",
                        "DemoPassw0rd!", UserRole.USER)
            print(f"created demo user {username}")
        db.commit()
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
