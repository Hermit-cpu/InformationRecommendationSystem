"""文章卡片与详情的统一序列化，叠加当前用户的个人状态。"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ..models.catalog import (
    Article,
    ArticleMedia,
    ArticleOrigin,
    ArticleVersion,
    ContentVersion,
    Source,
)
from ..models.personal import Favorite, Note, UserArticleState

DEFAULT_VIEWER_STATE = {
    "is_read": False,
    "is_favorited": False,
    "is_disliked": False,
    "has_note": False,
}


def _translation(version: ArticleVersion, *, include_status: bool = False) -> dict | None:
    ready = bool(
        version.translation_status == "ready" and version.title_zh
    )
    if not ready and not include_status:
        return None
    if version.translation_status == "none":
        return None
    return {
        "language": "zh-CN",
        "status": version.translation_status,
        "machine_generated": True,
        "title": version.title_zh,
        "summary": version.summary_zh,
        "provider": version.translation_provider,
        "model": version.translation_model,
        "error_code": version.translation_error,
        "translated_at": _iso(version.translated_at),
    }


def _is_web_url(value: str | None) -> bool:
    if not value:
        return False
    try:
        parts = urlsplit(value)
    except ValueError:
        return False
    return parts.scheme.lower() in ("http", "https") and bool(parts.netloc)


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()


def load_viewer_states(
    db: DbSession, user_id: uuid.UUID, article_ids: list[uuid.UUID]
) -> dict[uuid.UUID, dict]:
    if not article_ids:
        return {}
    states = {
        row.article_id: row
        for row in db.execute(
            select(UserArticleState).where(
                UserArticleState.user_id == user_id,
                UserArticleState.article_id.in_(article_ids),
            )
        ).scalars()
    }
    favorite_ids = set(
        db.execute(
            select(Favorite.article_id).where(
                Favorite.user_id == user_id,
                Favorite.article_id.in_(article_ids),
            )
        ).scalars()
    )
    note_ids = set(
        db.execute(
            select(Note.article_id).where(
                Note.user_id == user_id,
                Note.article_id.in_(article_ids),
                Note.deleted_at.is_(None),
                Note.body.is_not(None),
            )
        ).scalars()
    )
    result: dict[uuid.UUID, dict] = {}
    for article_id in article_ids:
        state = states.get(article_id)
        result[article_id] = {
            "is_read": bool(state and state.is_read),
            "is_favorited": article_id in favorite_ids,
            "is_disliked": bool(state and state.disliked_at is not None),
            "has_note": article_id in note_ids,
        }
    return result


def load_origins_by_article(
    db: DbSession, article_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[tuple[ArticleOrigin, Source]]]:
    if not article_ids:
        return {}
    rows = db.execute(
        select(ArticleOrigin, Source)
        .join(Source, ArticleOrigin.source_id == Source.id)
        .where(ArticleOrigin.article_id.in_(article_ids))
        .order_by(ArticleOrigin.first_seen_at, ArticleOrigin.id)
    ).all()
    grouped: dict[uuid.UUID, list[tuple[ArticleOrigin, Source]]] = defaultdict(list)
    for origin, source in rows:
        grouped[origin.article_id].append((origin, source))
    return grouped


def load_media_by_version(
    db: DbSession, version_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[ArticleMedia]]:
    if not version_ids:
        return {}
    rows = db.execute(
        select(ArticleMedia)
        .where(ArticleMedia.article_version_id.in_(version_ids))
        .order_by(ArticleMedia.position, ArticleMedia.id)
    ).scalars()
    grouped: dict[uuid.UUID, list[ArticleMedia]] = defaultdict(list)
    for media in rows:
        grouped[media.article_version_id].append(media)
    return grouped


def load_current_versions(
    db: DbSession, articles: list[Article]
) -> dict[uuid.UUID, ArticleVersion]:
    ids = [article.id for article in articles if article.current_version_id]
    if not ids:
        return {}
    versions = db.execute(
        select(ArticleVersion).where(ArticleVersion.id.in_(ids))
    ).scalars()
    return {version.article_id: version for version in versions}


def _cover(media_list: list[ArticleMedia]) -> dict | None:
    for media in media_list:
        if media.kind != "cover":
            continue
        if not media.display_allowed or media.availability != "available":
            return None
        return {
            "media_id": str(media.id),
            "url": f"/api/v1/media/{media.id}",
            "alt": media.alt_text or "",
            "credit": media.credit,
            "availability": media.availability,
        }
    return None


def _content_kind(media_list: list[ArticleMedia]) -> str:
    kinds = {media.kind for media in media_list}
    if "video_link" in kinds:
        return "video_link"
    if "cover" in kinds or "inline_image" in kinds:
        return "image_article"
    return "text_article"


def _video_reference(media_list: list[ArticleMedia]) -> dict | None:
    for media in media_list:
        if media.kind == "video_link" and _is_web_url(media.original_url):
            return {"capability": "external_link", "url": media.original_url}
    for media in media_list:
        if media.kind == "video_link":
            return {"capability": "placeholder"}
    return None


def topic_field(version: ArticleVersion) -> dict | None:
    from ..core.topics import TOPICS, TOPIC_CATALOG_VERSION

    if version.category_code and version.category_code in TOPICS:
        return {
            "code": version.category_code,
            "label": TOPICS[version.category_code],
            "dictionary_version": TOPIC_CATALOG_VERSION,
        }
    return None


def serialize_card(
    article: Article,
    version: ArticleVersion,
    origins: list[tuple[ArticleOrigin, Source]],
    media_list: list[ArticleMedia],
    viewer_state: dict,
    *,
    sort_time: datetime | None = None,
    sort_time_kind: str | None = None,
) -> dict:
    card = {
        "article_id": str(article.id),
        "article_version_id": str(version.id),
        "title": version.title,
        "summary": version.summary,
        "topic": topic_field(version),
        "sources": [
            {
                "id": str(source.id),
                "name": source.name,
                "language": source.language,
                "availability": "available" if source.enabled else "unavailable",
            }
            for _, source in origins
        ],
        "published_at": _iso(version.published_at),
        "date_quality": version.date_quality,
        "first_seen_at": _iso(article.first_seen_at),
        "content_kind": _content_kind(media_list),
        "cover": _cover(media_list),
        "viewer_state": viewer_state,
        "availability": article.display_status
        if article.display_status in ("active", "withdrawn")
        else "unavailable",
    }
    if sort_time is not None or sort_time_kind is not None:
        card["sort_time"] = _iso(sort_time)
        card["sort_time_kind"] = sort_time_kind
    translation = _translation(version)
    if translation is not None:
        card["translation"] = translation
    video = _video_reference(media_list)
    if video is not None:
        card["video_reference"] = video
    return card


def serialize_detail(
    db: DbSession,
    article: Article,
    version: ArticleVersion,
    origins: list[tuple[ArticleOrigin, Source]],
    media_list: list[ArticleMedia],
    viewer_state: dict,
    *,
    include_content: bool = True,
) -> dict:
    contents = (
        db.execute(
            select(ContentVersion)
            .where(ContentVersion.article_version_id == version.id)
            .order_by(ContentVersion.acquired_at, ContentVersion.id)
        ).scalars().all()
        if include_content
        else []
    )
    content_versions = []
    for content in contents:
        if not content.display_allowed or content.availability != "available":
            availability = content.availability
        else:
            availability = "available"
        content_versions.append(
            {
                "id": str(content.id),
                "scope": content.kind,
                "availability": availability,
                "blocks": content.blocks or [],
                "retention_until": _iso(content.retention_until),
            }
        )
    card = serialize_card(article, version, origins, media_list, viewer_state)
    card.update(
        {
            "author": version.author,
            "original_links": [
                {"source_id": str(origin.source_id), "url": origin.original_url}
                for origin, _ in origins
                if _is_web_url(origin.original_url)
            ],
            "content_versions": content_versions,
            "allowed_actions": ["detail_open"],
            "withdrawn_reason": article.withdrawn_reason
            if article.display_status == "withdrawn"
            else None,
        }
    )
    translation = _translation(version, include_status=True)
    if translation is not None:
        card["translation"] = translation
    return card
