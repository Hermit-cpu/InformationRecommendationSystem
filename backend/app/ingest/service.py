"""单来源采集入库：批次、条目结论、去重合并与质量统计。"""

from __future__ import annotations

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session as DbSession

from ..config import get_settings
from ..core.security import sha256_hex
from ..core.topics import map_category
from ..models.catalog import (
    Article,
    ArticleMedia,
    ArticleOrigin,
    ArticleUrlKey,
    ArticleVersion,
    ContentVersion,
    Source,
)
from ..models.ingest import IngestBatch, IngestItem
from ..models.jobs import Job
from ..db import SessionLocal
from .normalize import (
    NORMALIZER_VERSION,
    metadata_hash,
    strip_html,
    truncate,
    url_hash,
)
from .parse import PARSER_VERSION, ParsedEntry, parse_feed

PRIMARY_OUTCOMES = (
    "created",
    "updated",
    "unchanged",
    "duplicate",
    "rejected",
    "failed",
)


def _summary_blocks(summary_text: str | None) -> list[dict]:
    text = (summary_text or "").strip()
    if not text:
        return []
    return [{"block_id": "p1", "kind": "paragraph", "text": text, "media_id": None}]


def _rights(source: Source) -> str:
    return str((source.policy or {}).get("rights", "unverified"))


def _summary_allowed(rights: str) -> bool:
    return rights in ("summary_allowed", "full_text_allowed")


def _media_allowed(rights: str) -> bool:
    return rights in ("summary_allowed", "full_text_allowed")


def _process_entry(
    db: DbSession,
    batch: IngestBatch,
    source: Source,
    ordinal: int,
    entry: ParsedEntry,
) -> tuple[str, dict]:
    flags = dict(entry.quality_flags)
    if not entry.title:
        db.add(
            IngestItem(
                batch_id=batch.id,
                ordinal=ordinal,
                external_key=entry.external_key or None,
                outcome="rejected",
                reason_code="MISSING_TITLE",
                quality_flags={"reason_code": "MISSING_TITLE", **flags},
            )
        )
        return "rejected", flags
    if flags.get("url") == "invalid":
        db.add(
            IngestItem(
                batch_id=batch.id,
                ordinal=ordinal,
                external_key=entry.external_key or None,
                outcome="rejected",
                reason_code="INVALID_URL",
                quality_flags={"reason_code": "INVALID_URL", **flags},
            )
        )
        return "rejected", flags
    if not entry.url or not entry.normalized_url:
        db.add(
            IngestItem(
                batch_id=batch.id,
                ordinal=ordinal,
                external_key=entry.external_key or None,
                outcome="rejected",
                reason_code="MISSING_URL",
                quality_flags={"reason_code": "MISSING_URL", **flags},
            )
        )
        return "rejected", flags
    if not entry.external_key:
        db.add(
            IngestItem(
                batch_id=batch.id,
                ordinal=ordinal,
                external_key=None,
                outcome="rejected",
                reason_code="MISSING_IDENTIFIER",
                quality_flags={"reason_code": "MISSING_IDENTIFIER", **flags},
            )
        )
        return "rejected", flags

    rights = _rights(source)
    summary_allowed = _summary_allowed(rights)
    media_allowed = _media_allowed(rights)
    settings = get_settings()
    summary_text = (
        strip_html(entry.summary_html).strip() or None
        if summary_allowed
        else None
    )
    if summary_text and len(summary_text) > settings.summary_max_chars:
        summary_text = truncate(summary_text, settings.summary_max_chars)
    elif not summary_allowed and entry.summary_html:
        flags["summary"] = "policy_blocked"
    normalized = entry.normalized_url
    digest = url_hash(normalized)
    category_code = map_category(entry.category) or source.default_topic
    if entry.category and map_category(entry.category) is None:
        flags["category_unmapped"] = entry.category

    m_hash = metadata_hash(
        title=entry.title,
        summary=summary_text,
        author=entry.author,
        published_iso=entry.published_at.isoformat()
        if entry.published_at
        else None,
        category=entry.category,
    )

    origin = db.execute(
        select(ArticleOrigin).where(
            ArticleOrigin.source_id == source.id,
            ArticleOrigin.external_key == entry.external_key,
        )
    ).scalar_one_or_none()
    url_key = db.execute(
        select(ArticleUrlKey).where(ArticleUrlKey.url_hash == digest)
    ).scalar_one_or_none()

    def _attach_content(version: ArticleVersion, *, created: bool) -> None:
        if summary_allowed:
            blocks = _summary_blocks(summary_text)
            if blocks or created:
                content = ContentVersion(
                    article_version_id=version.id,
                    kind="summary",
                    blocks=blocks,
                    content_hash=sha256_hex(
                        (summary_text or "") + "|" + NORMALIZER_VERSION
                    ),
                    display_allowed=True,
                    model_processing_allowed=True,
                    policy_snapshot={
                        "rights": rights,
                        "store_summary": True,
                        "fetch_full_text": rights == "full_text_allowed",
                    },
                )
                db.add(content)
        position = 0
        for media in entry.media:
            db.add(
                ArticleMedia(
                    article_version_id=version.id,
                    kind=media.kind,
                    original_url=media.url,
                    alt_text=media.alt_text or "",
                    display_allowed=media_allowed,
                    position=position,
                )
            )
            position += 1

    if origin is not None:
        # 同一来源的同一外部标识：按元数据变化决定是否新版本
        article = db.get(Article, origin.article_id)
        version = db.get(ArticleVersion, article.current_version_id)
        origin.last_seen_at = func.now()
        if origin.normalized_url != normalized:
            origin.original_url = entry.url
            origin.normalized_url = normalized
            if url_key is None:
                db.add(
                    ArticleUrlKey(
                        url_hash=digest,
                        normalized_url=normalized,
                        article_id=article.id,
                        normalizer_version=NORMALIZER_VERSION,
                    )
                )
                db.flush()
            elif url_key.article_id != article.id:
                flags["url_key_conflict"] = normalized
        if version is not None and version.metadata_hash == m_hash:
            db.add(
                IngestItem(
                    batch_id=batch.id,
                    ordinal=ordinal,
                    external_key=entry.external_key,
                    article_id=article.id,
                    article_version_id=version.id,
                    outcome="unchanged",
                    quality_flags=flags,
                )
            )
            return "unchanged", flags
        next_no = (
            db.execute(
                select(func.max(ArticleVersion.version_no)).where(
                    ArticleVersion.article_id == article.id
                )
            ).scalar_one()
            or 0
        ) + 1
        new_version = ArticleVersion(
            article_id=article.id,
            version_no=next_no,
            title=entry.title,
            summary=summary_text,
            author=entry.author,
            category_code=category_code,
            published_at=entry.published_at,
            date_quality=entry.date_quality,
            primary_origin_id=origin.id,
            metadata_hash=m_hash,
            search_document=func.to_tsvector(
                "english", entry.title + " " + (summary_text or "")
            ),
        )
        db.add(new_version)
        db.flush()
        _attach_content(new_version, created=False)
        article.current_version_id = new_version.id
        article.revision += 1
        db.add(
            IngestItem(
                batch_id=batch.id,
                ordinal=ordinal,
                external_key=entry.external_key,
                article_id=article.id,
                article_version_id=new_version.id,
                outcome="updated",
                quality_flags=flags,
            )
        )
        return "updated", flags

    if url_key is not None:
        # 不同来源报道同一 URL：合并出处，不新建文章
        article = db.get(Article, url_key.article_id)
        existing_same_source = db.execute(
            select(ArticleOrigin).where(
                ArticleOrigin.article_id == article.id,
                ArticleOrigin.source_id == source.id,
            )
        ).scalar_one_or_none()
        if existing_same_source is not None:
            # 同文章同来源但外部标识不同：仍视为重复，不新增第二出处
            db.add(
                IngestItem(
                    batch_id=batch.id,
                    ordinal=ordinal,
                    external_key=entry.external_key,
                    article_id=article.id,
                    outcome="duplicate",
                    reason_code="SAME_SOURCE_SAME_URL",
                    quality_flags=flags,
                )
            )
            return "duplicate", flags
        new_origin = ArticleOrigin(
            article_id=article.id,
            source_id=source.id,
            external_key=entry.external_key,
            original_url=entry.url,
            normalized_url=normalized,
        )
        db.add(new_origin)
        db.flush()
        db.add(
            IngestItem(
                batch_id=batch.id,
                ordinal=ordinal,
                external_key=entry.external_key,
                article_id=article.id,
                outcome="duplicate",
                quality_flags=flags,
                origin_added=True,
            )
        )
        # URL 键已由首次入库建立（本分支正是通过它找到该文章），不再重复插入
        return "duplicate", {**flags, "origin_added": True}

    # 新文章：文章 + 版本 + 主出处 + URL 键 + 摘要正文
    article = Article(display_status="active")
    db.add(article)
    db.flush()
    origin = ArticleOrigin(
        article_id=article.id,
        source_id=source.id,
        external_key=entry.external_key,
        original_url=entry.url,
        normalized_url=normalized,
        publisher_label=source.name,
    )
    db.add(origin)
    db.flush()
    version = ArticleVersion(
        article_id=article.id,
        version_no=1,
        title=entry.title,
        summary=summary_text,
        author=entry.author,
        category_code=category_code,
        published_at=entry.published_at,
        date_quality=entry.date_quality,
        primary_origin_id=origin.id,
        metadata_hash=m_hash,
        search_document=func.to_tsvector(
            "english", entry.title + " " + (summary_text or "")
        ),
    )
    db.add(version)
    db.flush()
    _attach_content(version, created=True)
    article.current_version_id = version.id
    db.add(
        ArticleUrlKey(
            url_hash=digest,
            normalized_url=normalized,
            article_id=article.id,
            normalizer_version=NORMALIZER_VERSION,
        )
    )
    db.add(
        IngestItem(
            batch_id=batch.id,
            ordinal=ordinal,
            external_key=entry.external_key,
            article_id=article.id,
            article_version_id=version.id,
            outcome="created",
            quality_flags=flags,
            origin_added=True,
        )
    )
    return "created", flags


def run_ingest_job(db: DbSession, job: Job) -> dict:
    source_id = uuid.UUID(str(job.payload.get("source_id", "")))
    source = db.get(Source, source_id)
    if source is None:
        return {
            "state": "failed",
            "error_code": "SOURCE_NOT_FOUND",
            "result_ref": None,
        }
    existing_batch = db.execute(
        select(IngestBatch).where(IngestBatch.job_id == job.id)
    ).scalar_one_or_none()
    if existing_batch is not None:
        # 重试复用同一批次行（job_id 唯一）。先清空上次尝试的条目，
        # 否则同一 (batch_id, ordinal) 的再次插入会触发唯一约束。
        batch = existing_batch
        db.execute(delete(IngestItem).where(IngestItem.batch_id == batch.id))
        batch.started_at = func.now()
        batch.finished_at = None
        batch.result_outcome = None
        batch.counts = {}
        batch.source_revision = source.revision
    else:
        batch = IngestBatch(
            source_id=source.id,
            job_id=job.id,
            source_revision=source.revision,
            parser_version=PARSER_VERSION,
            normalizer_version=NORMALIZER_VERSION,
        )
        db.add(batch)
    db.flush()

    counts = {outcome: 0 for outcome in PRIMARY_OUTCOMES}
    extra: dict[str, int] = {}

    try:
        from .fetch import fetch_feed

        raw = fetch_feed(source.feed_url)
        feed = parse_feed(raw, source.feed_url)
    except Exception as exc:  # 单源失败不阻断其他来源；网络类失败可重试
        batch.finished_at = func.now()
        batch.result_outcome = "failed"
        batch.counts = {**counts, "error": "fetch_or_parse_failed"}
        source.last_ingest_at = func.now()
        source.last_ingest_outcome = "failed"
        db.commit()
        return {
            "state": "retry",
            "error_code": "INGEST_FETCH_FAILED",
            "sanitized_detail": {"reason": str(exc)[:200]},
        }

    for ordinal, entry in enumerate(feed.entries):
        outcome: str
        flags: dict
        try:
            with db.begin_nested():
                outcome, flags = _process_entry(
                    db, batch, source, ordinal, entry
                )
        except Exception as exc:
            # 保存点回滚仅放弃本条目；批次继续处理其余条目
            outcome, flags = "failed", {"reason_code": str(exc)[:80]}
        counts[outcome] += 1
        if outcome == "duplicate" and flags.get("origin_added"):
            extra["origins_added"] = extra.get("origins_added", 0) + 1
        if flags.get("date") == "missing":
            extra["missing_published_at"] = extra.get("missing_published_at", 0) + 1
        if outcome != "failed":
            # _process_entry 内部已写 IngestItem；失败路径在此补记
            continue
        with db.begin_nested():
            db.add(
                IngestItem(
                    batch_id=batch.id,
                    ordinal=ordinal,
                    external_key=entry.external_key,
                    outcome="failed",
                    reason_code="PROCESSING_ERROR",
                    quality_flags=flags,
                )
            )

    batch.finished_at = func.now()
    primary_total = sum(counts.values())
    batch.result_outcome = (
        "completed"
        if counts["failed"] == 0 and counts["rejected"] == 0
        else "completed_with_errors"
    )
    batch.counts = {**counts, **extra, "parsed": primary_total}
    source.last_ingest_at = func.now()
    source.last_ingest_outcome = batch.result_outcome
    db.commit()

    _enqueue_translations(db, batch, source)
    _enqueue_fulltext(db, batch, source)
    if counts["created"] or counts["updated"]:
        _enqueue_world_refresh(db)

    return {
        "state": "succeeded",
        "result_ref": {
            "batch_id": str(batch.id),
            "source_id": str(source.id),
            "counts": batch.counts,
        },
    }


def _enqueue_translations(
    db: DbSession, batch: IngestBatch, source: Source
) -> None:
    from ..translate.service import configured

    if not configured(db):
        return
    if not bool((source.policy or {}).get("translation", False)):
        return
    version_ids = db.execute(
        select(IngestItem.article_version_id)
        .where(
            IngestItem.batch_id == batch.id,
            IngestItem.outcome.in_(("created", "updated")),
            IngestItem.article_version_id.is_not(None),
        )
        .limit(30)
    ).scalars().all()
    if not version_ids:
        return
    for version_id in version_ids:
        db.add(
            Job(
                kind="translate_version",
                access_scope="system",
                payload={"version_id": str(version_id)},
            )
        )
    db.commit()


def _enqueue_fulltext(
    db: DbSession, batch: IngestBatch, source: Source
) -> None:
    if _rights(source) != "full_text_allowed":
        return
    version_ids = db.execute(
        select(IngestItem.article_version_id)
        .where(
            IngestItem.batch_id == batch.id,
            IngestItem.outcome.in_(("created", "updated")),
            IngestItem.article_version_id.is_not(None),
        )
        .limit(30)
    ).scalars().all()
    for version_id in version_ids:
        db.add(
            Job(
                kind="article_fulltext",
                access_scope="system",
                payload={"version_id": str(version_id)},
            )
        )
    if version_ids:
        db.commit()


def _enqueue_world_refresh(db: DbSession) -> None:
    from sqlalchemy import exists

    from ..models.jobs import Job as JobModel

    pending = db.execute(
        select(func.count())
        .select_from(JobModel)
        .where(
            JobModel.kind == "world_snapshot",
            JobModel.state.in_(("queued", "running", "retry_wait")),
        )
    ).scalar_one()
    if pending:
        return
    db.add(JobModel(kind="world_snapshot", access_scope="system", payload={}))
    db.commit()


def ingest_now(source_id: uuid.UUID) -> dict:
    """同步执行一次采集（供测试与 CLI 使用；正式路径走任务引擎）。"""
    db = SessionLocal()
    try:
        job = Job(
            kind="source_ingest",
            access_scope="system",
            payload={"source_id": str(source_id)},
        )
        db.add(job)
        db.commit()
        return run_ingest_job(db, job)
    finally:
        db.close()
