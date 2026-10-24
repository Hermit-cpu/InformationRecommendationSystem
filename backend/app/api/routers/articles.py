"""公共目录、文章列表/检索与详情。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import String, and_, exists, func, or_, select
from sqlalchemy.orm import Session as DbSession

from ...core.topics import topic_catalog
from ...db import get_db
from ...models.catalog import Article, ArticleMedia, ArticleOrigin, ArticleVersion, Source
from ...models.personal import UserArticleState
from ..cursors import decode_cursor, encode_cursor
from ..deps import current_user, session_context, write_guard
from ..problems import ProblemError
from ..serializers import (
    load_current_versions,
    load_media_by_version,
    load_origins_by_article,
    load_viewer_states,
    serialize_card,
    serialize_detail,
    topic_field,
)

router = APIRouter(
    prefix="", tags=["catalog"], dependencies=[Depends(session_context)]
)

DEFAULT_LIMIT = 20
MAX_LIMIT = 100


@router.get("/topics")
def list_topics(user=Depends(current_user)):
    return topic_catalog()


@router.get("/sources")
def list_sources(
    user=Depends(current_user), db: DbSession = Depends(get_db)
):
    sources = db.execute(
        select(Source).order_by(Source.name, Source.id)
    ).scalars().all()
    return [
        {
            "id": str(source.id),
            "name": source.name,
            "language": source.language,
            "availability": "available" if source.enabled else "unavailable",
        }
        for source in sources
    ]


def _content_kind_filter(kind: str):
    media_exists = exists().where(
        ArticleMedia.article_version_id == ArticleVersion.id
    )
    video_exists = exists().where(
        and_(
            ArticleMedia.article_version_id == ArticleVersion.id,
            ArticleMedia.kind == "video_link",
        )
    )
    image_exists = exists().where(
        and_(
            ArticleMedia.article_version_id == ArticleVersion.id,
            ArticleMedia.kind.in_(("cover", "inline_image")),
        )
    )
    if kind == "video_link":
        return video_exists
    if kind == "image_article":
        return and_(image_exists, ~video_exists)
    if kind == "text_article":
        return ~media_exists
    return None


@router.get("/articles")
def list_articles(
    request: Request,
    q: str | None = None,
    topic: str | None = None,
    source_id: uuid.UUID | None = None,
    content_kind: str | None = None,
    sort: str = "latest",
    cursor: str | None = None,
    limit: int = Query(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    user=Depends(current_user),
    db: DbSession = Depends(get_db),
):
    if sort not in ("latest", "relevance"):
        raise ProblemError(422, "SORT_INVALID", "sort 只支持 latest 或 relevance。")
    if sort == "relevance" and not q:
        raise ProblemError(
            422, "SORT_INVALID", "relevance 排序需要提供搜索词 q。"
        )
    if content_kind is not None and content_kind not in (
        "text_article",
        "image_article",
        "video_link",
    ):
        raise ProblemError(422, "CONTENT_KIND_INVALID", "内容类型无效。")

    version_alias = ArticleVersion
    conditions = [Article.display_status == "active"]
    ts_query = None
    if q:
        keyword = str(q).strip()
        ts_query = func.websearch_to_tsquery("english", keyword)
        conditions.append(
            or_(
                version_alias.search_document.op("@@")(ts_query),
                version_alias.title.icontains(keyword),
            )
        )
    else:
        # 无搜索词的浏览：隐藏当前用户负反馈的文章；
        # 带搜索词时保留，便于主动找回（viewer_state 标记 disliked）。
        conditions.append(
            ~exists().where(
                and_(
                    UserArticleState.article_id == Article.id,
                    UserArticleState.user_id == user.id,
                    UserArticleState.disliked_at.is_not(None),
                )
            )
        )
    if topic:
        conditions.append(version_alias.category_code == topic)
    if source_id is not None:
        conditions.append(
            exists().where(
                and_(
                    ArticleOrigin.article_id == Article.id,
                    ArticleOrigin.source_id == source_id,
                )
            )
        )
    kind_condition = (
        _content_kind_filter(content_kind) if content_kind else None
    )
    if kind_condition is not None:
        conditions.append(kind_condition)

    cursor_payload: dict = {}
    if cursor:
        cursor_payload = decode_cursor(cursor)
        if cursor_payload.get("sort") != sort or cursor_payload.get("q") != (q or ""):
            raise ProblemError(
                400,
                "CURSOR_EXPIRED",
                "翻页游标与当前筛选条件不匹配，请重新查询。",
            )

    if sort == "latest":
        time_expr = func.coalesce(
            version_alias.published_at, Article.first_seen_at
        )
        conditions_with_cursor = list(conditions)
        if "last_time" in cursor_payload:
            conditions_with_cursor.append(
                or_(
                    time_expr < cursor_payload["last_time"],
                    and_(
                        time_expr == cursor_payload["last_time"],
                        Article.id < cursor_payload["last_id"],
                    ),
                )
            )
        rows = (
            db.execute(
                select(Article, version_alias, time_expr.label("sort_time"))
                .join(version_alias, Article.current_version_id == version_alias.id)
                .where(and_(*conditions_with_cursor))
                .order_by(time_expr.desc(), Article.id.desc())
                .limit(limit + 1)
            )
            .all()
        )
        has_more = len(rows) > limit
        rows = rows[:limit]
        items = []
        article_ids = [article.id for article, _, _ in rows]
        viewer_states = load_viewer_states(db, user.id, article_ids)
        origins = load_origins_by_article(db, article_ids)
        media = load_media_by_version(db, [version.id for _, version, _ in rows])
        for article, version, sort_time in rows:
            items.append(
                serialize_card(
                    article,
                    version,
                    origins.get(article.id, []),
                    media.get(version.id, []),
                    viewer_states.get(article.id, {"is_read": False, "is_favorited": False, "is_disliked": False, "has_note": False}),
                    sort_time=sort_time,
                    sort_time_kind="published_at"
                    if version.published_at is not None
                    else "first_seen_at",
                )
            )
        next_cursor = None
        if has_more and rows:
            last_article, last_version, last_time = rows[-1]
            next_cursor = encode_cursor(
                {
                    "sort": sort,
                    "q": q or "",
                    "last_time": last_time.isoformat(),
                    "last_id": str(last_article.id),
                }
            )
        return {"items": items, "next_cursor": next_cursor, "has_more": has_more}

    # relevance：ts_rank 降序 + 稳定尾键
    rank_expr = func.ts_rank(version_alias.search_document, ts_query)
    conditions_with_cursor = list(conditions)
    if "last_rank" in cursor_payload:
        conditions_with_cursor.append(
            or_(
                rank_expr < cursor_payload["last_rank"],
                and_(
                    rank_expr == cursor_payload["last_rank"],
                    Article.id < cursor_payload["last_id"],
                ),
            )
        )
    rows = (
        db.execute(
            select(Article, version_alias, rank_expr.label("rank"))
            .join(version_alias, Article.current_version_id == version_alias.id)
            .where(and_(*conditions_with_cursor))
            .order_by(rank_expr.desc(), Article.id.desc())
            .limit(limit + 1)
        )
        .all()
    )
    has_more = len(rows) > limit
    rows = rows[:limit]
    items = []
    article_ids = [article.id for article, _, _ in rows]
    viewer_states = load_viewer_states(db, user.id, article_ids)
    origins = load_origins_by_article(db, article_ids)
    media = load_media_by_version(db, [version.id for _, version, _ in rows])
    now = datetime.now(UTC)
    for article, version, _rank in rows:
        items.append(
            serialize_card(
                article,
                version,
                origins.get(article.id, []),
                media.get(version.id, []),
                viewer_states.get(article.id, {"is_read": False, "is_favorited": False, "is_disliked": False, "has_note": False}),
                sort_time=now,
                sort_time_kind="relevance",
            )
        )
    next_cursor = None
    if has_more and rows:
        last_article, _, last_rank = rows[-1]
        next_cursor = encode_cursor(
            {
                "sort": sort,
                "q": q or "",
                "last_rank": float(last_rank),
                "last_id": str(last_article.id),
            }
        )
    return {"items": items, "next_cursor": next_cursor, "has_more": has_more}


@router.get("/articles/{article_id}")
def article_detail(
    article_id: uuid.UUID,
    version_id: uuid.UUID | None = None,
    user=Depends(current_user),
    db: DbSession = Depends(get_db),
):
    article = db.get(Article, article_id)
    if article is None:
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在。")
    if version_id is not None:
        version = db.get(ArticleVersion, version_id)
        if version is None or version.article_id != article.id:
            raise ProblemError(404, "VERSION_NOT_FOUND", "文章版本不存在。")
    else:
        if article.current_version_id is None:
            raise ProblemError(404, "ARTICLE_NOT_READY", "文章尚无可用版本。")
        version = db.get(ArticleVersion, article.current_version_id)
    viewer_states = load_viewer_states(db, user.id, [article.id])
    origins = load_origins_by_article(db, [article.id])
    media = load_media_by_version(db, [version.id])
    return serialize_detail(
        db,
        article,
        version,
        origins.get(article.id, []),
        media.get(version.id, []),
        viewer_states.get(
            article.id,
            {"is_read": False, "is_favorited": False, "is_disliked": False, "has_note": False},
        ),
    )


@router.get("/articles/{article_id}/similar")
def similar_articles(
    article_id: uuid.UUID,
    user=Depends(current_user),
    db: DbSession = Depends(get_db),
):
    article = db.get(Article, article_id)
    if article is None:
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在。")
    # 相似报道关系依赖阶段5的特征计算；阶段4诚实返回空列表。
    return []


@router.get("/media/{media_id}", response_class=RedirectResponse)
def media_redirect(
    media_id: uuid.UUID,
    user=Depends(current_user),
    db: DbSession = Depends(get_db),
):
    media = db.get(ArticleMedia, media_id)
    if (
        media is None
        or not media.display_allowed
        or media.availability != "available"
        or not media.original_url
    ):
        raise ProblemError(404, "MEDIA_UNAVAILABLE", "媒体不可用。")
    # 阶段4未缓存远程图片：按来源许可重定向到原始地址，由浏览器直连加载。
    return RedirectResponse(media.original_url, status_code=302)
