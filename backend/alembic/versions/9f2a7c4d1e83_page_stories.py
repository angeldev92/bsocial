"""stories a page publishes

Revision ID: 9f2a7c4d1e83
Revises: c4f6a8b02d35
Create Date: 2026-12-20 14:05:00.000000+00:00

A story keeps the person who published it in `author_id`; `container_id` adds the page
it was published for. Personal stories leave it empty, so every existing row and every
existing read behaves exactly as before.
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = '9f2a7c4d1e83'
down_revision = 'c4f6a8b02d35'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('stories', sa.Column('container_id', sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f('fk_stories_container_id_content_containers'),
        'stories',
        'content_containers',
        ['container_id'],
        ['id'],
        ondelete='CASCADE',
    )
    op.create_index('ix_stories_container_expires', 'stories', ['container_id', 'expires_at'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_stories_container_expires', table_name='stories')
    op.drop_constraint(op.f('fk_stories_container_id_content_containers'), 'stories', type_='foreignkey')
    op.drop_column('stories', 'container_id')
