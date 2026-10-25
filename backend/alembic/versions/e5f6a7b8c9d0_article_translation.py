"""add machine translation fields to article versions

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-10-25 12:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e5f6a7b8c9d0"
down_revision: Union[str, Sequence[str], None] = "d4e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "article_versions",
        sa.Column("title_zh", sa.Text(), nullable=True),
        schema="app",
    )
    op.add_column(
        "article_versions",
        sa.Column("summary_zh", sa.Text(), nullable=True),
        schema="app",
    )
    op.add_column(
        "article_versions",
        sa.Column(
            "translation_status",
            sa.String(length=16),
            server_default="none",
            nullable=False,
        ),
        schema="app",
    )
    op.add_column(
        "article_versions",
        sa.Column("translation_provider", sa.String(length=64), nullable=True),
        schema="app",
    )
    op.add_column(
        "article_versions",
        sa.Column("translation_model", sa.String(length=128), nullable=True),
        schema="app",
    )
    op.add_column(
        "article_versions",
        sa.Column("translation_error", sa.String(length=64), nullable=True),
        schema="app",
    )
    op.add_column(
        "article_versions",
        sa.Column("translated_at", sa.DateTime(timezone=True), nullable=True),
        schema="app",
    )


def downgrade() -> None:
    for column in (
        "translated_at",
        "translation_error",
        "translation_model",
        "translation_provider",
        "translation_status",
        "summary_zh",
        "title_zh",
    ):
        op.drop_column("article_versions", column, schema="app")
