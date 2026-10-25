"""来源、文章、版本、出处、正文与媒体模型。"""

import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db import Base
from .account import utcnow


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120))
    feed_url: Mapped[str] = mapped_column(Text, unique=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    default_topic: Mapped[str | None] = mapped_column(String(32), nullable=True)
    schedule: Mapped[dict] = mapped_column(JSONB, default=dict)
    language: Mapped[str] = mapped_column(String(8), default="en")
    policy: Mapped[dict] = mapped_column(JSONB, default=dict)
    policy_revision: Mapped[int] = mapped_column(BigInteger, default=1)
    revision: Mapped[int] = mapped_column(BigInteger, default=1)
    last_ingest_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_ingest_outcome: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )


class ArticleOrigin(Base):
    __tablename__ = "article_origins"
    __table_args__ = (
        UniqueConstraint("id", "article_id", name="uq_article_origins_id_article"),
        UniqueConstraint(
            "source_id", "external_key", name="uq_article_origins_source_key"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    article_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.articles.id", ondelete="RESTRICT")
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.sources.id", ondelete="RESTRICT")
    )
    external_key: Mapped[str] = mapped_column(Text)
    original_url: Mapped[str] = mapped_column(Text)
    normalized_url: Mapped[str] = mapped_column(Text)
    first_seen_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    last_seen_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    publisher_label: Mapped[str | None] = mapped_column(Text, nullable=True)

    article: Mapped["Article"] = relationship(back_populates="origins")  # type: ignore[name-defined]


class ArticleVersion(Base):
    __tablename__ = "article_versions"
    __table_args__ = (
        UniqueConstraint(
            "article_id", "version_no", name="uq_article_versions_article_no"
        ),
        UniqueConstraint(
            "id", "article_id", name="uq_article_versions_id_article"
        ),
        ForeignKeyConstraint(
            ["primary_origin_id", "article_id"],
            ["app.article_origins.id", "app.article_origins.article_id"],
            name="fk_article_versions_primary_origin_composite",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    article_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.articles.id", ondelete="RESTRICT")
    )
    version_no: Mapped[int] = mapped_column(Integer, default=1)
    title: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    author: Mapped[str | None] = mapped_column(Text, nullable=True)
    category_code: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    language: Mapped[str] = mapped_column(String(8), default="en")
    published_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    date_quality: Mapped[str] = mapped_column(String(16), default="missing")
    primary_origin_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    metadata_hash: Mapped[str] = mapped_column(String(64))
    search_document: Mapped[object | None] = mapped_column(
        TSVECTOR, nullable=True
    )
    title_zh: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_zh: Mapped[str | None] = mapped_column(Text, nullable=True)
    translation_status: Mapped[str] = mapped_column(
        String(16), default="none"
    )
    translation_provider: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    translation_model: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    translation_error: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    translated_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )

    article: Mapped["Article"] = relationship(  # type: ignore[name-defined]
        back_populates="versions",
        foreign_keys=[article_id],
    )
    contents: Mapped[list["ContentVersion"]] = relationship(back_populates="version")
    media: Mapped[list["ArticleMedia"]] = relationship(back_populates="version")


class Article(Base):
    __tablename__ = "articles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["current_version_id", "id"],
            ["app.article_versions.id", "app.article_versions.article_id"],
            name="fk_articles_current_version_composite",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    current_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.article_versions.id", ondelete="RESTRICT",
                   use_alter=True, name="fk_articles_current_version"),
        nullable=True,
    )
    display_status: Mapped[str] = mapped_column(String(16), default="active")
    first_seen_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    withdrawn_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    withdrawn_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    revision: Mapped[int] = mapped_column(BigInteger, default=1)
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )

    versions: Mapped[list[ArticleVersion]] = relationship(
        back_populates="article",
        foreign_keys=[ArticleVersion.article_id],
    )
    origins: Mapped[list[ArticleOrigin]] = relationship(back_populates="article")


class ArticleUrlKey(Base):
    __tablename__ = "article_url_keys"

    url_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    normalized_url: Mapped[str] = mapped_column(Text)
    article_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.articles.id", ondelete="RESTRICT")
    )
    normalizer_version: Mapped[str] = mapped_column(String(16), default="v1")
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class ContentVersion(Base):
    __tablename__ = "content_versions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    article_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.article_versions.id", ondelete="RESTRICT")
    )
    kind: Mapped[str] = mapped_column(String(16))  # summary/full/partial
    blocks: Mapped[list] = mapped_column(JSONB, default=list)
    content_hash: Mapped[str] = mapped_column(String(64))
    extractor_version: Mapped[str] = mapped_column(String(32), default="rss-v1")
    acquired_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    display_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    model_processing_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    retention_until: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    availability: Mapped[str] = mapped_column(String(16), default="available")
    policy_snapshot: Mapped[dict] = mapped_column(JSONB, default=dict)

    version: Mapped[ArticleVersion] = relationship(back_populates="contents")


class ArticleMedia(Base):
    __tablename__ = "article_media"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    article_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.article_versions.id", ondelete="RESTRICT")
    )
    kind: Mapped[str] = mapped_column(String(16))  # cover/inline_image/video_link
    original_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    artifact_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.artifacts.id", ondelete="RESTRICT"), nullable=True
    )
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    credit: Mapped[str | None] = mapped_column(Text, nullable=True)
    alt_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    availability: Mapped[str] = mapped_column(String(16), default="available")

    version: Mapped[ArticleVersion] = relationship(back_populates="media")
