"""把获准展示的文章材料固定为一次 AI 输入。"""

from __future__ import annotations

import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models.ai import AIInput
from ..models.catalog import Article, ArticleVersion, ContentVersion


class InsufficientInput(Exception):
    pass


def build_input(
    db: Session,
    article: Article,
    version: ArticleVersion,
    strategy: str = "prefer_body_allow_summary",
) -> AIInput:
    contents = db.execute(
        select(ContentVersion)
        .where(
            ContentVersion.article_version_id == version.id,
            ContentVersion.display_allowed.is_(True),
            ContentVersion.availability == "available",
        )
        .order_by(ContentVersion.acquired_at, ContentVersion.id)
    ).scalars().all()
    full = next((item for item in contents if item.kind == "full"), None)
    summary = next((item for item in contents if item.kind == "summary"), None)
    chosen = full or summary
    segments: list[dict] = []
    scope = "summary"
    if chosen is not None:
        scope = "full" if chosen.kind == "full" else "summary"
        for block in chosen.blocks or []:
            text = str(block.get("text") or "").strip()
            if not text:
                continue
            segments.append(
                {
                    "segment_key": f"{chosen.kind}:{block.get('block_id', len(segments))}",
                    "block_id": str(block.get("block_id") or len(segments)),
                    "text": text,
                }
            )
    if not segments and version.summary:
        segments = [
            {
                "segment_key": "summary:p1",
                "block_id": "p1",
                "text": version.summary.strip(),
            }
        ]
        scope = "summary"
    if not segments:
        raise InsufficientInput("article has no usable text")

    settings = get_settings()
    truncated = False
    total = 0
    kept: list[dict] = []
    for segment in segments:
        text = segment["text"]
        remaining = settings.ai_max_input_chars - total
        if remaining <= 0:
            truncated = True
            break
        if len(text) > remaining:
            kept.append({**segment, "text": text[:remaining]})
            truncated = True
            total += remaining
            break
        kept.append(segment)
        total += len(text)
    if not kept:
        raise InsufficientInput("article text budget is empty")
    if truncated:
        scope = "partial"

    text_hash = hashlib.sha256(
        "\n".join(segment["text"] for segment in kept).encode("utf-8")
    ).hexdigest()
    row = AIInput(
        article_id=article.id,
        article_version_id=version.id,
        scope=scope,
        segments=kept,
        text_hash=text_hash,
        truncated=truncated,
        availability="available",
    )
    db.add(row)
    db.flush()
    return row
