"""messages can answer other messages

Revision ID: b3e5f7a91c24
Revises: a7d1c4e9b602
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "b3e5f7a91c24"
down_revision = "a7d1c4e9b602"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("reply_to_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_messages_reply_to_id", "messages", "messages", ["reply_to_id"], ["id"], ondelete="SET NULL"
    )
    op.create_index("ix_messages_reply_to", "messages", ["reply_to_id"])


def downgrade() -> None:
    op.drop_index("ix_messages_reply_to", table_name="messages")
    op.drop_constraint("fk_messages_reply_to_id", "messages", type_="foreignkey")
    op.drop_column("messages", "reply_to_id")
