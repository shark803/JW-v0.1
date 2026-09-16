"""access_tokens table (PAT)

Revision ID: 0002_access_tokens
Revises: 0001_initial
Create Date: 2026-06-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_access_tokens"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "access_tokens",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("owner", sa.String(length=128), nullable=True),
        sa.Column("data", sa.JSON(), nullable=False),
    )
    op.create_index("ix_access_tokens_owner", "access_tokens", ["owner"])


def downgrade() -> None:
    op.drop_index("ix_access_tokens_owner", table_name="access_tokens")
    op.drop_table("access_tokens")
