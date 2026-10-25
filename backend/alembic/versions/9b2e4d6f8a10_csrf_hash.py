"""store only csrf token hashes

Revision ID: 9b2e4d6f8a10
Revises: 7c1f0a2b9d31
Create Date: 2026-10-25 12:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "9b2e4d6f8a10"
down_revision: Union[str, Sequence[str], None] = "7c1f0a2b9d31"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 旧的明文防伪令牌无法反推摘要；升级时统一让用户重新登录。
    op.execute("DELETE FROM app.sessions")
    op.add_column(
        "sessions",
        sa.Column("csrf_hash", sa.String(length=64), nullable=False),
        schema="app",
    )
    op.drop_column("sessions", "csrf_token", schema="app")


def downgrade() -> None:
    op.add_column(
        "sessions",
        sa.Column("csrf_token", sa.String(length=64), nullable=False),
        schema="app",
    )
    op.drop_column("sessions", "csrf_hash", schema="app")
