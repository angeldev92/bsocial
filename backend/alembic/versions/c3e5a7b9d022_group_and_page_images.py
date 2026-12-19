"""groups and pages get an avatar and a cover

Both are media rows the owner uploads, so they are nullable foreign keys with SET NULL: a
deleted media row must not delete the group, and the page simply falls back to its gradient.
A page already had an accent colour; the cover is what makes it look like a place rather than
a coloured rectangle.

Revision ID: c3e5a7b9d022
Revises: b2d4f6a8c011
Create Date: 2026-12-19
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "c3e5a7b9d022"
down_revision = "b2d4f6a8c011"
branch_labels = None
depends_on = None


def _add(table: str) -> None:
    op.add_column(table, sa.Column("avatar_id", sa.Uuid(as_uuid=True), nullable=True))
    op.add_column(table, sa.Column("cover_id", sa.Uuid(as_uuid=True), nullable=True))
    for column in ("avatar_id", "cover_id"):
        op.create_foreign_key(
            op.f(f"fk_{table}_{column}_media_files"),
            table,
            "media_files",
            [column],
            ["id"],
            ondelete="SET NULL",
        )


def _drop(table: str) -> None:
    for column in ("avatar_id", "cover_id"):
        op.drop_constraint(op.f(f"fk_{table}_{column}_media_files"), table, type_="foreignkey")
    op.drop_column(table, "cover_id")
    op.drop_column(table, "avatar_id")


def upgrade() -> None:
    _add("social_groups")
    _add("pages")


def downgrade() -> None:
    _drop("pages")
    _drop("social_groups")
