"""仅对明确允许全文的来源抓取并提取正文。"""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from urllib.parse import urljoin

import httpx
import trafilatura
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ..config import get_settings
from ..models.catalog import (
    Article,
    ArticleOrigin,
    ArticleVersion,
    ContentVersion,
    Source,
)
from ..models.jobs import Job
from .fetch import _ensure_public_target, _validate_url

FULLTEXT_MAX_BYTES = 8 * 1024 * 1024


def fetch_article_html(url: str) -> str:
    _validate_url(url)
    settings = get_settings()
    current = url
    for _ in range(4):
        _ensure_public_target(current)
        chunks = bytearray()
        with httpx.Client(
            timeout=settings.fetch_timeout_seconds,
            follow_redirects=False,
            headers={"user-agent": "infosys-ingest/0.1"},
        ) as client:
            with client.stream("GET", current) as response:
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location", "")
                    if not location:
                        raise RuntimeError("redirect_without_location")
                    current = urljoin(current, location)
                    continue
                response.raise_for_status()
                content_type = response.headers.get("content-type", "")
                if "html" not in content_type.lower():
                    raise RuntimeError("not_html")
                for chunk in response.iter_bytes():
                    chunks.extend(chunk)
                    if len(chunks) > FULLTEXT_MAX_BYTES:
                        raise RuntimeError("article_too_large")
                return bytes(chunks).decode("utf-8", errors="replace")
    raise RuntimeError("too_many_redirects")


def extract_text(html: str) -> str | None:
    text = trafilatura.extract(
        html,
        include_comments=False,
        include_tables=False,
        favor_precision=True,
    )
    return text.strip() if text and text.strip() else None


def _blocks(text: str) -> list[dict]:
    paragraphs = [part.strip() for part in text.split("\n") if part.strip()]
    return [
        {
            "block_id": f"p{index}",
            "kind": "paragraph",
            "text": paragraph,
            "media_id": None,
        }
        for index, paragraph in enumerate(paragraphs, start=1)
    ]


def run_fulltext_job(db: DbSession, job: Job) -> dict:
    version_id = uuid.UUID(str((job.payload or {}).get("version_id", "")))
    version = db.get(ArticleVersion, version_id)
    if version is None:
        return {"state": "failed", "error_code": "VERSION_NOT_FOUND"}
    existing = db.execute(
        select(ContentVersion).where(
            ContentVersion.article_version_id == version.id,
            ContentVersion.kind == "full",
        )
    ).scalar_one_or_none()
    if existing is not None and existing.availability == "available":
        return {"state": "succeeded", "result_ref": {"version_id": str(version.id)}}

    article = db.get(Article, version.article_id)
    origin = (
        db.get(ArticleOrigin, version.primary_origin_id)
        if version.primary_origin_id
        else None
    )
    source = db.get(Source, origin.source_id) if origin else None
    if (
        article is None
        or origin is None
        or source is None
        or (source.policy or {}).get("rights") != "full_text_allowed"
    ):
        return {
            "state": "failed",
            "error_code": "FULLTEXT_NOT_ALLOWED",
            "sanitized_detail": {"reason": "来源未允许全文"},
        }
    if article.display_status != "active":
        return {"state": "failed", "error_code": "ARTICLE_UNAVAILABLE"}
    try:
        html = fetch_article_html(origin.original_url)
        text = extract_text(html)
    except Exception as exc:  # noqa: BLE001
        return {
            "state": "retry",
            "error_code": "FULLTEXT_FETCH_FAILED",
            "sanitized_detail": {"reason": type(exc).__name__},
        }
    if not text:
        return {"state": "failed", "error_code": "FULLTEXT_EMPTY"}
    blocks = _blocks(text)
    db.add(
        ContentVersion(
            article_version_id=version.id,
            kind="full",
            blocks=blocks,
            content_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(),
            extractor_version="trafilatura-2",
            display_allowed=True,
            model_processing_allowed=True,
            acquired_at=datetime.now(UTC),
            policy_snapshot={
                "rights": "full_text_allowed",
                "source_id": str(source.id),
                "original_url": origin.original_url,
            },
        )
    )
    db.commit()
    return {
        "state": "succeeded",
        "result_ref": {"version_id": str(version.id), "blocks": len(blocks)},
    }


def enqueue_fulltext_jobs(db: DbSession, limit: int = 30) -> int:
    rows = db.execute(
        select(ArticleVersion, Source)
        .join(Article, Article.current_version_id == ArticleVersion.id)
        .join(
            ArticleOrigin,
            ArticleVersion.primary_origin_id == ArticleOrigin.id,
        )
        .join(Source, ArticleOrigin.source_id == Source.id)
        .where(Article.display_status == "active")
        .limit(limit)
    ).all()
    created = 0
    for version, source in rows:
        if (source.policy or {}).get("rights") != "full_text_allowed":
            continue
        existing = db.execute(
            select(ContentVersion.id).where(
                ContentVersion.article_version_id == version.id,
                ContentVersion.kind == "full",
            )
        ).scalar_one_or_none()
        if existing is not None:
            continue
        db.add(
            Job(
                kind="article_fulltext",
                access_scope="system",
                payload={"version_id": str(version.id)},
            )
        )
        created += 1
    db.commit()
    return created
