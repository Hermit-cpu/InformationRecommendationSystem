"""个人模型配置（阶段6接入真实调用；此处先建立存储结构与诚实状态）。"""

import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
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


class AIInput(Base):
    """一次生成实际发送给模型的可核对材料片段。"""

    __tablename__ = "ai_inputs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    article_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.articles.id", ondelete="RESTRICT")
    )
    article_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.article_versions.id", ondelete="RESTRICT")
    )
    scope: Mapped[str] = mapped_column(String(16))  # summary/partial/full
    segments: Mapped[list] = mapped_column(JSONB, default=list)
    text_hash: Mapped[str] = mapped_column(String(64), default="")
    truncated: Mapped[bool] = mapped_column(Boolean, default=False)
    availability: Mapped[str] = mapped_column(String(16), default="available")
    retention_until: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class AIRun(Base):
    __tablename__ = "ai_runs"
    __table_args__ = (UniqueConstraint("active_key", name="uq_ai_runs_active_key"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.users.id", ondelete="CASCADE")
    )
    article_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.articles.id", ondelete="RESTRICT")
    )
    article_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.article_versions.id", ondelete="RESTRICT")
    )
    input_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.ai_inputs.id", ondelete="RESTRICT"), nullable=True
    )
    operation: Mapped[str] = mapped_column(String(32))
    state: Mapped[str] = mapped_column(String(16), default="queued")
    generation_mode: Mapped[str] = mapped_column(String(24), default="reuse_or_create")
    input_strategy: Mapped[str] = mapped_column(
        String(32), default="prefer_body_allow_summary"
    )
    output_language: Mapped[str] = mapped_column(String(16), default="zh-CN")
    config_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.model_configs.id", ondelete="SET NULL"), nullable=True
    )
    config_revision: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    protocol: Mapped[str] = mapped_column(String(48), default="")
    model_name: Mapped[str] = mapped_column(String(256), default="")
    result: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    usage: Mapped[dict] = mapped_column(JSONB, default=dict)
    quality_status: Mapped[str] = mapped_column(String(32), default="pending")
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    context_manifest: Mapped[dict] = mapped_column(JSONB, default=dict)
    active_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    retention_until: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    availability: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    completed_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class AIConversation(Base):
    __tablename__ = "ai_conversations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.users.id", ondelete="CASCADE")
    )
    article_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.articles.id", ondelete="RESTRICT")
    )
    article_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.article_versions.id", ondelete="RESTRICT")
    )
    root_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.ai_runs.id", ondelete="RESTRICT"), unique=True
    )
    revision: Mapped[int] = mapped_column(BigInteger, default=1)
    availability: Mapped[str] = mapped_column(String(16), default="available")
    retention_until: Mapped[object] = mapped_column(DateTime(timezone=True))
    active_run_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class AITurn(Base):
    __tablename__ = "ai_turns"
    __table_args__ = (
        UniqueConstraint("conversation_id", "seq", name="uq_ai_turns_seq"),
        UniqueConstraint("run_id", name="uq_ai_turns_run"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.ai_conversations.id", ondelete="CASCADE")
    )
    seq: Mapped[int] = mapped_column(Integer)
    question: Mapped[str] = mapped_column(Text)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.ai_runs.id", ondelete="RESTRICT")
    )
    retry_of_turn_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class TranslationConfig(Base):
    """系统级标题+摘要翻译配置；密钥加密存储且只写不读。"""

    __tablename__ = "translation_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    base_url: Mapped[str] = mapped_column(String(2048), default="")
    model: Mapped[str] = mapped_column(String(256), default="")
    secret_ciphertext: Mapped[str | None] = mapped_column(
        String(2048), nullable=True
    )
    secret_hint: Mapped[str | None] = mapped_column(String(16), nullable=True)
    revision: Mapped[int] = mapped_column(BigInteger, default=1)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
