"""采集批次与条目模型。"""

import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base
from .account import utcnow


class IngestBatch(Base):
    __tablename__ = "ingest_batches"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.sources.id", ondelete="RESTRICT")
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.jobs.id", ondelete="RESTRICT"), unique=True
    )
    source_revision: Mapped[int] = mapped_column(default=1)
    parser_version: Mapped[str] = mapped_column(String(32), default="feedparser-6")
    normalizer_version: Mapped[str] = mapped_column(String(16), default="v1")
    started_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    finished_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    result_outcome: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    counts: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )


class IngestItem(Base):
    __tablename__ = "ingest_items"
    __table_args__ = (
        UniqueConstraint("batch_id", "ordinal", name="uq_ingest_items_ordinal"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.ingest_batches.id", ondelete="RESTRICT")
    )
    ordinal: Mapped[int] = mapped_column(Integer)
    external_key: Mapped[str | None] = mapped_column(nullable=True)
    article_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    article_version_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    outcome: Mapped[str] = mapped_column(String(16))  # created/updated/unchanged/duplicate/rejected/failed
    reason_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    quality_flags: Mapped[dict] = mapped_column(JSONB, default=dict)
    origin_added: Mapped[bool] = mapped_column(Boolean, default=False)
