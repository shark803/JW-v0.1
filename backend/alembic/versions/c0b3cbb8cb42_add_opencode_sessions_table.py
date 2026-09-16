"""add opencode_sessions table

Revision ID: c0b3cbb8cb42
Revises: 0003_users
Create Date: 2026-07-08 10:08:33.625198
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c0b3cbb8cb42'
down_revision: str | None = '0003_users'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('opencode_sessions',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('project_id', sa.String(length=64), nullable=True),
    sa.Column('user', sa.String(length=128), nullable=False),
    sa.Column('source', sa.String(length=32), nullable=False),
    sa.Column('data', sa.JSON(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_opencode_sessions_project_id'), 'opencode_sessions', ['project_id'], unique=False)
    op.create_index(op.f('ix_opencode_sessions_source'), 'opencode_sessions', ['source'], unique=False)
    op.create_index(op.f('ix_opencode_sessions_user'), 'opencode_sessions', ['user'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_opencode_sessions_user'), table_name='opencode_sessions')
    op.drop_index(op.f('ix_opencode_sessions_source'), table_name='opencode_sessions')
    op.drop_index(op.f('ix_opencode_sessions_project_id'), table_name='opencode_sessions')
    op.drop_table('opencode_sessions')
