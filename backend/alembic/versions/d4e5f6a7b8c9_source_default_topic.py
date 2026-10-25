"""add source default topic

Revision ID: d4e5f6a7b8c9
Revises: 9b2e4d6f8a10
Create Date: 2026-10-25 12:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, Sequence[str], None] = "9b2e4d6f8a10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "sources",
        sa.Column("default_topic", sa.String(length=32), nullable=True),
        schema="app",
    )


def downgrade() -> None:
    op.drop_column("sources", "default_topic", schema="app")
