"""allow one person to own many group containers

A content container was unique per (kind, owner), which is right for a person's
personal container and wrong for groups: one person may own several. The uniqueness
becomes partial - personal containers only.

Revision ID: a3d1c5e77b21
Revises: f1afa540bb74
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "a3d1c5e77b21"
down_revision = "f1afa540bb74"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("uq_content_containers_kind_owner", "content_containers", type_="unique")
    op.create_index(
        "uq_content_containers_user_owner",
        "content_containers",
        ["owner_id"],
        unique=True,
        postgresql_where=sa.text("kind = 'user'"),
    )


def downgrade() -> None:
    op.drop_index("uq_content_containers_user_owner", table_name="content_containers")
    op.create_unique_constraint(
        "uq_content_containers_kind_owner", "content_containers", ["kind", "owner_id"]
    )
