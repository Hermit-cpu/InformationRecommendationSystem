"""算法配置、运行配置、特征模型与推荐快照模型。"""

import uuid

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.dialects.postgresql import DOUBLE_PRECISION
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db import Base
from .account import utcnow


class AlgorithmConfig(Base):
    __tablename__ = "algorithm_configs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    algorithm: Mapped[str] = mapped_column(String(16))  # baseline/content/hybrid
    schema_version: Mapped[int] = mapped_column(Integer, default=1)
    parameters: Mapped[dict] = mapped_column(JSONB, default=dict)
    code_version: Mapped[str] = mapped_column(String(32), default="v1")
    config_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="draft")
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )


class FeatureModel(Base):
    __tablename__ = "feature_models"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    vocabulary_artifact_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.artifacts.id", ondelete="RESTRICT"), nullable=True
    )
    fit_manifest_artifact_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.artifacts.id", ondelete="RESTRICT"), nullable=True
    )
    preprocessor_version: Mapped[str] = mapped_column(String(32), default="")
    feature_hash: Mapped[str] = mapped_column(String(64), default="")
    vocabulary: Mapped[list] = mapped_column(JSONB, default=list)
    idf: Mapped[list] = mapped_column(JSONB, default=list)
    parameters: Mapped[dict] = mapped_column(JSONB, default=dict)
    document_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class RuntimeConfig(Base):
    __tablename__ = "runtime_config"

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, default=1)
    personal_algorithm_config_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.algorithm_configs.id", ondelete="RESTRICT"), nullable=True
    )
    world_algorithm_config_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.algorithm_configs.id", ondelete="RESTRICT"), nullable=True
    )
    active_feature_model_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.feature_models.id", ondelete="RESTRICT"), nullable=True
    )
    search_config_version: Mapped[str] = mapped_column(String(16), default="ts-v1")
    revision: Mapped[int] = mapped_column(BigInteger, default=1)
    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class Curation(Base):
    __tablename__ = "curations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    article_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.articles.id", ondelete="RESTRICT")
    )
    priority: Mapped[int] = mapped_column(Integer, default=0)
    starts_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    ends_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    withdrawn_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.users.id", ondelete="SET NULL"), nullable=True
    )
    revision: Mapped[int] = mapped_column(BigInteger, default=1)
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class FeedSnapshot(Base):
    __tablename__ = "feed_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(16))  # personal/world
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.users.id", ondelete="RESTRICT"), nullable=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.jobs.id", ondelete="RESTRICT"), unique=True
    )
    algorithm_config_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.algorithm_configs.id", ondelete="RESTRICT")
    )
    feature_model_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.feature_models.id", ondelete="RESTRICT"), nullable=True
    )
    profile_revision: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    input_manifest: Mapped[dict] = mapped_column(JSONB, default=dict)
    input_manifest_artifact_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.artifacts.id", ondelete="RESTRICT"), nullable=True
    )
    data_digest: Mapped[str] = mapped_column(String(128), default="")
    generated_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    expires_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )

    items: Mapped[list["FeedItem"]] = relationship(back_populates="snapshot")


class FeedItem(Base):
    __tablename__ = "feed_items"
    __table_args__ = (
        UniqueConstraint(
            "snapshot_id", "article_id", name="uq_feed_items_snapshot_article"
        ),
        ForeignKeyConstraint(
            ["article_id", "article_version_id"],
            ["app.article_versions.article_id", "app.article_versions.id"],
            name="fk_feed_items_article_version",
            ondelete="RESTRICT",
        ),
    )

    snapshot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.feed_snapshots.id", ondelete="RESTRICT"), primary_key=True
    )
    rank: Mapped[int] = mapped_column(Integer, primary_key=True)
    article_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True))
    article_version_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    score: Mapped[float] = mapped_column(DOUBLE_PRECISION, default=0.0)
    components: Mapped[dict] = mapped_column(JSONB, default=dict)
    reasons: Mapped[list] = mapped_column(JSONB, default=list)
    curation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.curations.id", ondelete="RESTRICT"), nullable=True
    )

    snapshot: Mapped[FeedSnapshot] = relationship(back_populates="items")
