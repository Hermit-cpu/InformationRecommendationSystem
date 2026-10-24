"""个人模型配置（阶段6接入真实调用；此处先建立存储结构与诚实状态）。"""

import uuid

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base
from .account import utcnow


class ModelConfig(Base):
    __tablename__ = "model_configs"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_model_configs_user"),
        UniqueConstraint("id", "user_id", name="uq_model_configs_id_user"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.users.id", ondelete="CASCADE")
    )
    protocol: Mapped[str] = mapped_column(String(48))
    base_url: Mapped[str] = mapped_column(String(2048))
    model_name: Mapped[str] = mapped_column(String(256))
    secret_ciphertext: Mapped[str | None] = mapped_column(String(512), nullable=True)
    key_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    secret_hint: Mapped[str | None] = mapped_column(String(16), nullable=True)
    allowed_options: Mapped[dict] = mapped_column(JSONB, default=dict)
    revision: Mapped[int] = mapped_column(BigInteger, default=1)
    validation_revision: Mapped[int | None] = mapped_column(nullable=True)
    validation_status: Mapped[str] = mapped_column(String(16), default="unvalidated")
    deleted_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow)
