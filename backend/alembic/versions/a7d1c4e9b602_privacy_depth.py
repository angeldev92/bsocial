"""privacy depth: comment policy, friends visibility, discoverability, activity

Revision ID: a7d1c4e9b602
Revises: f6a8b0c2d345
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "a7d1c4e9b602"
down_revision = "f6a8b0c2d345"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "user_settings",
        sa.Column("who_can_comment", sa.String(length=20), nullable=False, server_default="everyone"),
    )
    op.add_column(
        "user_settings",
        sa.Column("who_can_see_friends", sa.String(length=20), nullable=False, server_default="everyone"),
    )
    op.add_column(
        "user_settings",
        sa.Column("discoverable", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column("users", sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "last_active_at")
    op.drop_column("user_settings", "discoverable")
    op.drop_column("user_settings", "who_can_see_friends")
    op.drop_column("user_settings", "who_can_comment")
