"""管理端：来源配置、采集任务、批次与数据质量。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from ...core.idempotency import (
    canonical_request_hash,
    ensure_same_request,
    find_or_prepare,
    record_idempotency,
    require_key,
)
from ...core.topics import TOPICS
from ...db import get_db
from ...jobs import engine
from ...jobs.scheduler import valid_cron
from ...models.account import User
from ...models.catalog import Article, ArticleOrigin, ArticleVersion, Source
from ...models.ingest import IngestBatch, IngestItem
from ...models.jobs import Job
from ..cursors import decode_cursor, encode_cursor
from ..deps import require_admin
from ..etag import current_revision_from_if_match
from ..etag_builders import source_etag
from ..problems import ProblemError
from .admin_common import admin_router, audit_event, recent_batches, serialize_admin_job

router = admin_router()

RIGHTS_POLICIES = ("metadata_only", "summary_allowed", "full_text_allowed", "unverified")


def _serialize_source(db: DbSession, source: Source) -> dict:
    last_job = db.execute(
        select(Job)
        .join(IngestBatch, IngestBatch.job_id == Job.id)
        .where(IngestBatch.source_id == source.id)
        .order_by(Job.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    return {
        "id": str(source.id),
        "name": source.name,
        "feed_url": source.feed_url,
        "enabled": source.enabled,
        "default_topic": source.default_topic,
        "schedule": (source.schedule or {}).get("expression", ""),
        "rights_policy": (source.policy or {}).get("rights", "unverified"),
        "revision": source.revision,
        "etag": source_etag(source),
        "last_job_id": str(last_job.id) if last_job else None,
        "last_job_state": last_job.state if last_job else None,
        "last_checked_at": source.last_ingest_at.isoformat()
        if source.last_ingest_at
        else None,
    }


class SourceInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    feed_url: str = Field(min_length=1, max_length=2048)
    default_topic: str | None = None
    schedule: str = Field(default="", max_length=64)
    rights_policy: str


class SourcePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    feed_url: str | None = Field(default=None, min_length=1, max_length=2048)
    enabled: bool | None = None
    default_topic: str | None = None
    schedule: str | None = Field(default=None, max_length=64)
    rights_policy: str | None = None


def _validate_default_topic(value: str | None) -> str | None:
    if value in (None, ""):
        return None
    if value not in TOPICS:
        raise ProblemError(422, "TOPIC_UNKNOWN", "默认主题不在主题目录中。")
    return value


def _validate_feed_url(url: str) -> None:
    try:
        parts = urlsplit(url)
    except ValueError:
        raise ProblemError(422, "SOURCE_URL_INVALID", "订阅地址格式无效。") from None
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ProblemError(422, "SOURCE_URL_INVALID", "订阅地址必须是有效的 http/https URL。")
    if parts.username or parts.password:
        raise ProblemError(
            422,
            "SOURCE_URL_INVALID",
            "订阅地址不允许携带凭据。",
        )
    if parts.fragment:
        raise ProblemError(
            422,
            "SOURCE_URL_INVALID",
            "订阅地址不允许携带片段。",
        )


@router.get("/admin/overview")
def overview(
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    now = datetime.now(UTC)
    window_start = now - timedelta(hours=24)
    source_count = db.scalar(
        select(func.count(Source.id)).where(Source.id.is_not(None))
    )
    active_sources = db.scalar(
        select(func.count(Source.id)).where(Source.enabled.is_(True))
    )
    article_count = db.scalar(
        select(func.count(Article.id)).where(Article.display_status == "active")
    )
    failed_jobs = db.scalar(
        select(func.count(Job.id)).where(
            Job.state.in_(("failed", "uncertain")),
            Job.created_at >= window_start,
        )
    )
    batches = recent_batches(db, limit=5)
    return {
        "simulated": False,
        "generated_at": now.isoformat(),
        "source_count": source_count,
        "active_source_count": active_sources,
        "article_count": article_count,
        "recent_processed_count": sum(item["processed_count"] for item in batches),
        "failed_jobs": failed_jobs,
        "recent_batches": batches,
    }


@router.get("/admin/sources")
def list_sources(
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    sources = (
        db.execute(
            select(Source)
            .where(Source.id.is_not(None))
            .order_by(Source.created_at)
        )
        .scalars()
        .all()
    )
    return [_serialize_source(db, source) for source in sources]


@router.post("/admin/sources", status_code=201)
def create_source(
    body: SourceInput,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    feed_url = str(body.feed_url).strip()
    _validate_feed_url(feed_url)
    default_topic = _validate_default_topic(body.default_topic)
    if body.schedule.strip() and not valid_cron(body.schedule):
        raise ProblemError(422, "SCHEDULE_INVALID", "采集周期不是有效的 cron 表达式。")
    if body.rights_policy not in RIGHTS_POLICIES:
        raise ProblemError(422, "RIGHTS_POLICY_INVALID", "版权策略取值无效。")
    duplicate = db.execute(
        select(Source).where(Source.feed_url == feed_url)
    ).scalar_one_or_none()
    if duplicate is not None:
        raise ProblemError(409, "SOURCE_EXISTS", "该订阅地址已存在。")
    source = Source(
        name=str(body.name).strip(),
        feed_url=feed_url,
        default_topic=default_topic,
        schedule={"expression": str(body.schedule)},
        policy={"rights": str(body.rights_policy)},
    )
    db.add(source)
    db.flush()
    audit_event(
        db,
        admin,
        "source.created",
        "source",
        str(source.id),
        {"name": source.name, "rights_policy": body.rights_policy},
        request,
    )
    db.commit()
    return _serialize_source(db, source)


@router.patch("/admin/sources/{source_id}")
def patch_source(
    source_id: uuid.UUID,
    body: SourcePatch,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    source = db.get(Source, source_id)
    if source is None:
        raise ProblemError(404, "SOURCE_NOT_FOUND", "来源不存在。")
    current_revision_from_if_match(
        request, source.revision, "source", str(source.id)
    )
    changes: dict = {}
    if body.feed_url is not None and body.feed_url != source.feed_url:
        feed_url = str(body.feed_url).strip()
        _validate_feed_url(feed_url)
        source.feed_url = feed_url
        changes["feed_url"] = True
    if body.name is not None:
        source.name = str(body.name).strip()
        changes["name"] = source.name
    if body.enabled is not None:
        source.enabled = body.enabled
        changes["enabled"] = body.enabled
    if body.default_topic is not None:
        source.default_topic = _validate_default_topic(body.default_topic)
        changes["default_topic"] = source.default_topic
    if body.schedule is not None:
        if body.schedule.strip() and not valid_cron(body.schedule):
            raise ProblemError(
                422, "SCHEDULE_INVALID", "采集周期不是有效的 cron 表达式。"
            )
        source.schedule = {"expression": str(body.schedule)}
        changes["schedule"] = body.schedule
    if body.rights_policy is not None:
        if body.rights_policy not in RIGHTS_POLICIES:
            raise ProblemError(422, "RIGHTS_POLICY_INVALID", "版权策略取值无效。")
        source.policy = {**(source.policy or {}), "rights": str(body.rights_policy)}
        source.policy_revision += 1
        changes["rights_policy"] = body.rights_policy
    source.revision += 1
    audit_event(db, admin, "source.updated", "source", str(source.id), changes, request)
    db.commit()
    return _serialize_source(db, source)


@router.post("/admin/sources/{source_id}/ingest-jobs", status_code=202)
def create_ingest_job(
    source_id: uuid.UUID,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    key = require_key(request)
    request_hash = canonical_request_hash(request)
    source = db.get(Source, source_id)
    if source is None:
        raise ProblemError(404, "SOURCE_NOT_FOUND", "来源不存在。")
    existing = find_or_prepare(
        db,
        user_id=admin.id,
        operation="source_ingest",
        key=key,
        request_hash=request_hash,
    )
    if existing is not None:
        ensure_same_request(existing, request_hash)
        job = db.get(Job, existing.resource_id)
        if job is not None:
            return serialize_admin_job(job)
    pending_jobs = (
        db.execute(
            select(Job).where(
                Job.kind == "source_ingest",
                Job.state.in_(("queued", "running", "retry_wait")),
            )
        )
        .scalars()
        .all()
    )
    source_key = str(source.id)
    if any((job.payload or {}).get("source_id") == source_key for job in pending_jobs):
        raise ProblemError(
            409, "INGEST_ALREADY_RUNNING", "该来源已有采集任务在执行。"
        )
    job = engine.create_job(
        db,
        kind="source_ingest",
        access_scope="system",
        requested_by=admin.id,
        payload={"source_id": source_key},
    )
    audit_event(
        db, admin, "source.ingest_job_created", "job", str(job.id),
        {"source_id": source_key}, request,
    )
    record_idempotency(
        db,
        user_id=admin.id,
        operation="source_ingest",
        key=key,
        request_hash=request_hash,
        resource_type="job",
        resource_id=job.id,
    )
    db.commit()
    return serialize_admin_job(job)


@router.get("/admin/ingest-batches")
def list_batches(
    source_id: uuid.UUID | None = None,
    state: str | None = None,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    if state is not None and state not in (
        "queued",
        "running",
        "retry_wait",
        "succeeded",
        "failed",
        "cancel_requested",
        "cancelled",
        "uncertain",
    ):
        raise ProblemError(422, "STATE_INVALID", "任务状态无效。")
    return recent_batches(db, limit=50, source_id=source_id, state=state)


@router.get("/admin/ingest-batches/{batch_id}")
def batch_detail(
    batch_id: uuid.UUID,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    batch = db.get(IngestBatch, batch_id)
    if batch is None:
        raise ProblemError(404, "BATCH_NOT_FOUND", "采集批次不存在。")
    source = db.get(Source, batch.source_id)
    job = db.get(Job, batch.job_id)
    counts = batch.counts or {}
    return {
        "id": str(batch.id),
        "job_id": str(job.id) if job else None,
        "source_id": str(source.id) if source else None,
        "source_name": source.name if source else "",
        "state": job.state if job else "failed",
        "processed_count": int(counts.get("parsed", 0)),
        "inserted_count": int(counts.get("created", 0)),
        "duplicate_count": int(counts.get("duplicate", 0)),
        "rejected_count": int(counts.get("rejected", 0)),
        "started_at": batch.started_at.isoformat() if batch.started_at else None,
        "finished_at": batch.finished_at.isoformat() if batch.finished_at else None,
        "error_code": job.error_code if job else None,
        "counts": counts,
        "parser_version": batch.parser_version,
        "normalizer_version": batch.normalizer_version,
        "result_outcome": batch.result_outcome,
    }


def _load_batch_items(
    db: DbSession, batch_id: uuid.UUID, last_ordinal: int, limit: int
) -> list[IngestItem]:
    return list(
        db.execute(
            select(IngestItem)
            .where(
                IngestItem.batch_id == batch_id,
                IngestItem.ordinal > last_ordinal,
            )
            .order_by(IngestItem.ordinal)
            .limit(limit)
        ).scalars()
    )


@router.get("/admin/ingest-batches/{batch_id}/items")
def batch_items(
    batch_id: uuid.UUID,
    cursor: str | None = None,
    limit: int = 50,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    batch = db.get(IngestBatch, batch_id)
    if batch is None:
        raise ProblemError(404, "BATCH_NOT_FOUND", "采集批次不存在。")
    page_limit = min(int(limit), 100)
    last_ordinal = -1
    if cursor:
        payload = decode_cursor(cursor)
        if payload.get("batch_id") != str(batch.id):
            raise ProblemError(
                400, "CURSOR_INVALID", "翻页游标与当前采集批次不匹配。"
            )
        last_ordinal = int(payload.get("last_ordinal", -1))
    rows = _load_batch_items(db, batch.id, last_ordinal, page_limit)
    has_more = len(rows) == page_limit
    return {
        "items": [
            {
                "ordinal": row.ordinal,
                "external_key": row.external_key,
                "article_id": str(row.article_id) if row.article_id else None,
                "article_version_id": str(row.article_version_id)
                if row.article_version_id
                else None,
                "outcome": row.outcome,
                "reason_code": row.reason_code,
                "quality_flags": row.quality_flags or {},
                "origin_added": row.origin_added,
            }
            for row in rows
        ],
        "next_cursor": encode_cursor(
            {"batch_id": str(batch.id), "last_ordinal": rows[-1].ordinal}
        )
        if has_more and rows
        else None,
        "has_more": has_more,
    }


@router.get("/admin/data-quality")
def data_quality(
    scope: str = "global",
    batch_id: uuid.UUID | None = None,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    if scope not in ("global", "batch"):
        raise ProblemError(422, "SCOPE_INVALID", "scope 只支持 global 或 batch。")
    if scope == "batch" and batch_id is None:
        raise ProblemError(
            422, "BATCH_ID_REQUIRED", "scope=batch 时必须提供 batch_id。"
        )
    now = datetime.now(UTC)
    if scope == "batch":
        batch = db.get(IngestBatch, batch_id)
        if batch is None:
            raise ProblemError(404, "BATCH_NOT_FOUND", "采集批次不存在。")
        items = db.execute(
            select(IngestItem).where(IngestItem.batch_id == batch.id)
        ).scalars().all()
        version_ids = [
            item.article_version_id for item in items if item.article_version_id
        ]
        versions = db.execute(
            select(ArticleVersion).where(ArticleVersion.id.in_(version_ids))
        ).scalars().all()
        counts = batch.counts or {}
        topic_distribution = [
            {"key": code, "label": label, "count": 0}
            for code, label in TOPICS.items()
        ]
        for version in versions:
            if version.category_code:
                for entry in topic_distribution:
                    if entry["key"] == version.category_code:
                        entry["count"] += 1
        return {
            "simulated": False,
            "scope": "batch",
            "batch_id": str(batch.id),
            "quality_version": "q-v1",
            "generated_at": now.isoformat(),
            "before_count": int(counts.get("parsed", 0)),
            "after_count": int(counts.get("created", 0)),
            "duplicate_count": int(counts.get("duplicate", 0)),
            "rejected_count": int(counts.get("rejected", 0)),
            "missing_dates": int(counts.get("missing_published_at", 0)),
            "missing_topics": sum(
                1 for version in versions if not version.category_code
            ),
            "topic_distribution": topic_distribution,
            "source_distribution": [],
        }

    grouped = db.execute(
        select(ArticleVersion.category_code, func.count(ArticleVersion.id))
        .join(Article, ArticleVersion.article_id == Article.id)
        .where(
            Article.display_status == "active",
            Article.current_version_id == ArticleVersion.id,
        )
        .group_by(ArticleVersion.category_code)
    ).all()
    topic_map = {code: count for code, count in grouped}
    total = db.scalar(
        select(func.count(Article.id)).where(Article.display_status == "active")
    )
    missing_dates = db.scalar(
        select(func.count(ArticleVersion.id))
        .join(Article, ArticleVersion.article_id == Article.id)
        .where(
            Article.current_version_id == ArticleVersion.id,
            ArticleVersion.date_quality != "valid",
        )
    )
    origins_total = db.scalar(
        select(func.count(ArticleOrigin.id)).where(ArticleOrigin.id.is_not(None))
    )
    return {
        "simulated": False,
        "scope": "global",
        "batch_id": None,
        "quality_version": "q-v1",
        "generated_at": now.isoformat(),
        "before_count": total,
        "after_count": total,
        "duplicate_count": max(origins_total - total, 0),
        "rejected_count": 0,
        "missing_dates": missing_dates,
        "missing_topics": total
        - sum(count for code, count in topic_map.items() if code),
        "topic_distribution": [
            {"key": code, "label": label, "count": topic_map.get(code, 0)}
            for code, label in TOPICS.items()
        ],
        "source_distribution": [],
    }
