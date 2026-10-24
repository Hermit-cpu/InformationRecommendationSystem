"""个人兴趣、阅读状态、负反馈与历史。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ...core.topics import TOPICS, TOPIC_CATALOG_VERSION
from ...db import get_db
from ...models.account import User
from ...models.catalog import Article, ArticleVersion
from ...models.personal import (
    Favorite,
    FavoriteGroupItem,
    Note,
    UserArticleState,
    UserEvent,
    UserInterest,
)
from ..cursors import decode_cursor, encode_cursor
from ..deps import current_user, session_context, write_guard
from ..etag import current_revision_from_if_match, revision_etag
from ..problems import ProblemError
from ..serializers import (
    DEFAULT_VIEWER_STATE,
    load_current_versions,
    load_media_by_version,
    load_origins_by_article,
    load_viewer_states,
    serialize_card,
)

router = APIRouter(
    prefix="/me",
    tags=["personal"],
    dependencies=[Depends(session_context), Depends(write_guard)],
)

HISTORY_PAGE_SIZE = 20


def _get_or_create_interests(db: DbSession, user: User) -> UserInterest:
    interests = db.get(UserInterest, user.id)
    if interests is None:
        interests = UserInterest(
            user_id=user.id,
            topic_codes=[],
            english_keywords=[],
            topic_catalog_version=TOPIC_CATALOG_VERSION,
        )
        db.add(interests)
        db.flush()
    return interests


def _serialize_interests(interests: UserInterest) -> dict:
    return {
        "topics": list(interests.topic_codes or []),
        "english_keywords": list(interests.english_keywords or []),
        "dictionary_version": interests.topic_catalog_version,
        "revision": interests.revision,
    }


def _personal_state(
    db: DbSession, user: User, article: Article
) -> dict:
    viewer = load_viewer_states(db, user.id, [article.id]).get(
        article.id, dict(DEFAULT_VIEWER_STATE)
    )
    favorite = db.execute(
        select(Favorite).where(
            Favorite.user_id == user.id, Favorite.article_id == article.id
        )
    ).scalar_one_or_none()
    group_ids: list[str] = []
    if favorite is not None:
        group_ids = [
            str(row.group_id)
            for row in db.execute(
                select(FavoriteGroupItem).where(
                    FavoriteGroupItem.favorite_id == favorite.id
                )
            ).scalars()
        ]
    note = db.execute(
        select(Note).where(
            Note.user_id == user.id, Note.article_id == article.id
        )
    ).scalar_one_or_none()
    if note is None:
        note_status = "none"
    elif note.deleted_at is not None:
        note_status = "deleted"
    else:
        note_status = "active"
    state = db.get(UserArticleState, (user.id, article.id))
    return {
        "viewer_state": viewer,
        "group_ids": group_ids,
        "note_status": note_status,
        "feedback": bool(viewer["is_disliked"]),
    }


def _bump_preference(db: DbSession, user: User) -> None:
    user.preference_revision += 1


def _record_event(
    db: DbSession,
    user: User,
    *,
    event_type: str,
    article_id: uuid.UUID | None,
    client_event_id: uuid.UUID | None = None,
    payload_hash: str = "",
) -> None:
    db.add(
        UserEvent(
            user_id=user.id,
            client_event_id=client_event_id or uuid.uuid4(),
            article_id=article_id,
            event_type=event_type,
            payload_hash=payload_hash,
        )
    )


class InterestsInput(BaseModel):
    topics: list[str] = Field(max_length=50)
    english_keywords: list[str] = Field(max_length=50)


class ReadStateInput(BaseModel):
    is_read: bool


class FeedbackInput(BaseModel):
    kind: str


@router.get("/interests")
def get_interests(
    request: Request,
    response: Response,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    interests = _get_or_create_interests(db, user)
    response.headers["ETag"] = revision_etag(
        "interests", str(user.id), interests.revision
    )
    return _serialize_interests(interests)


@router.put("/interests")
def put_interests(
    body: InterestsInput,
    request: Request,
    response: Response,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    interests = _get_or_create_interests(db, user)
    current_revision_from_if_match(
        request, interests.revision, "interests", str(user.id)
    )
    unknown = [code for code in body.topics if code not in TOPICS]
    if unknown:
        raise ProblemError(
            422,
            "TOPIC_UNKNOWN",
            f"未知主题编码：{', '.join(unknown[:5])}。",
        )
    keywords: list[str] = []
    for keyword in body.english_keywords:
        trimmed = keyword.strip()
        if not trimmed or len(trimmed) > 100:
            raise ProblemError(
                422, "KEYWORD_INVALID", "英文关键词须为 1—100 个字符。"
            )
        if trimmed.lower() not in {item.lower() for item in keywords}:
            keywords.append(trimmed)
    deduped_topics = list(dict.fromkeys(body.topics))
    interests.topic_codes = deduped_topics
    interests.english_keywords = keywords
    interests.topic_catalog_version = TOPIC_CATALOG_VERSION
    interests.revision += 1
    _bump_preference(db, user)
    db.commit()
    response.headers["ETag"] = revision_etag(
        "interests", str(user.id), interests.revision
    )
    return _serialize_interests(interests)


@router.get("/articles/{article_id}/state")
def article_state(
    article_id: uuid.UUID,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    article = db.get(Article, article_id)
    if article is None:
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在。")
    return _personal_state(db, user, article)


class ReadingEventInput(BaseModel):
    client_event_id: uuid.UUID
    article_id: uuid.UUID
    event_type: str
    snapshot_id: uuid.UUID | None = None
    client_occurred_at: datetime | None = None


@router.post("/reading-events")
def reading_event(
    body: ReadingEventInput,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    if body.event_type != "detail_open":
        raise ProblemError(422, "EVENT_TYPE_INVALID", "暂不支持该事件类型。")
    article = db.get(Article, body.article_id)
    if article is None:
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在。")
    existing = db.execute(
        select(UserEvent).where(
            UserEvent.user_id == user.id,
            UserEvent.client_event_id == body.client_event_id,
        )
    ).scalar_one_or_none()
    if existing is not None:
        state = db.get(UserArticleState, (user.id, article.id))
        return {"is_read": bool(state and state.is_read)}
    db.add(
        UserEvent(
            user_id=user.id,
            client_event_id=body.client_event_id,
            article_id=article.id,
            event_type="detail_open",
            snapshot_id=body.snapshot_id,
            client_occurred_at=body.client_occurred_at,
        )
    )
    state = db.get(UserArticleState, (user.id, article.id))
    now = datetime.now(UTC)
    if state is None:
        state = UserArticleState(
            user_id=user.id, article_id=article.id, is_read=True, last_opened_at=now
        )
        db.add(state)
    else:
        state.is_read = True
        state.last_opened_at = now
        state.revision += 1
    _bump_preference(db, user)
    db.commit()
    return {"is_read": True}


@router.put("/articles/{article_id}/read-state")
def read_state(
    article_id: uuid.UUID,
    body: ReadStateInput,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    if body.is_read is not False:
        raise ProblemError(
            422, "READ_STATE_INVALID", "当前只支持标记为未读（is_read=false）。"
        )
    article = db.get(Article, article_id)
    if article is None:
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在。")
    state = db.get(UserArticleState, (user.id, article.id))
    if state is not None and state.is_read:
        state.is_read = False  # 只改当前状态，不清除 last_opened_at 与历史
        state.revision += 1
        _record_event(db, user, event_type="mark_unread", article_id=article.id)
        _bump_preference(db, user)
        db.commit()
    return _personal_state(db, user, article)


@router.put("/articles/{article_id}/feedback")
def set_feedback(
    article_id: uuid.UUID,
    body: FeedbackInput,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    if body.kind != "not_interested":
        raise ProblemError(422, "FEEDBACK_KIND_INVALID", "暂只支持 not_interested。")
    article = db.get(Article, article_id)
    if article is None:
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在。")
    state = db.get(UserArticleState, (user.id, article.id))
    now = datetime.now(UTC)
    if state is None:
        state = UserArticleState(
            user_id=user.id, article_id=article.id, disliked_at=now
        )
        db.add(state)
    elif state.disliked_at is None:
        state.disliked_at = now
        state.revision += 1
    else:
        return _personal_state(db, user, article)  # 重复提交不重复加权
    _record_event(db, user, event_type="feedback_added", article_id=article.id)
    _bump_preference(db, user)
    db.commit()
    return _personal_state(db, user, article)


@router.delete("/articles/{article_id}/feedback")
def remove_feedback(
    article_id: uuid.UUID,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    article = db.get(Article, article_id)
    if article is None:
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在。")
    state = db.get(UserArticleState, (user.id, article.id))
    if state is not None and state.disliked_at is not None:
        state.disliked_at = None
        state.revision += 1
        _record_event(db, user, event_type="feedback_removed", article_id=article.id)
        _bump_preference(db, user)
        db.commit()
    return _personal_state(db, user, article)


def _page_cards(
    db: DbSession, user: User, rows: list[tuple[Article, ArticleVersion]]
) -> list[dict]:
    article_ids = [article.id for article, _ in rows]
    viewer_states = load_viewer_states(db, user.id, article_ids)
    origins = load_origins_by_article(db, article_ids)
    media = load_media_by_version(db, [version.id for _, version in rows])
    return [
        serialize_card(
            article,
            version,
            origins.get(article.id, []),
            media.get(version.id, []),
            viewer_states.get(article.id, dict(DEFAULT_VIEWER_STATE)),
        )
        for article, version in rows
    ]


@router.get("/history")
def history(
    cursor: str | None = None,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    conditions = [
        UserArticleState.user_id == user.id,
        UserArticleState.last_opened_at.is_not(None),
    ]
    payload: dict = {}
    if cursor:
        payload = decode_cursor(cursor)
        conditions.append(
            (UserArticleState.last_opened_at < payload["last_opened_at"])
            | (
                (UserArticleState.last_opened_at == payload["last_opened_at"])
                & (UserArticleState.article_id < payload["last_id"])
            )
        )
    rows = (
        db.execute(
            select(UserArticleState, Article, ArticleVersion)
            .join(Article, UserArticleState.article_id == Article.id)
            .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
            .where(*conditions)
            .order_by(
                UserArticleState.last_opened_at.desc(),
                UserArticleState.article_id.desc(),
            )
            .limit(HISTORY_PAGE_SIZE + 1)
        )
        .all()
    )
    has_more = len(rows) > HISTORY_PAGE_SIZE
    rows = rows[:HISTORY_PAGE_SIZE]
    article_ids = [article.id for _, article, _ in rows]
    viewer_states = load_viewer_states(db, user.id, article_ids)
    origins = load_origins_by_article(db, article_ids)
    media = load_media_by_version(db, [version.id for _, _, version in rows])
    items = [
        {
            "article": serialize_card(
                article,
                version,
                origins.get(article.id, []),
                media.get(version.id, []),
                viewer_states.get(article.id, dict(DEFAULT_VIEWER_STATE)),
            ),
            "last_opened_at": state.last_opened_at.isoformat(),
            "viewer_state": viewer_states.get(
                article.id, dict(DEFAULT_VIEWER_STATE)
            ),
        }
        for state, article, version in rows
    ]
    next_cursor = None
    if has_more and rows:
        last_state, last_article, _ = rows[-1]
        next_cursor = encode_cursor(
            {
                "last_opened_at": last_state.last_opened_at.isoformat(),
                "last_id": str(last_article.id),
            }
        )
    return {"items": items, "next_cursor": next_cursor, "has_more": has_more}


@router.get("/feedback")
def feedback_list(
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    rows = (
        db.execute(
            select(UserArticleState, Article, ArticleVersion)
            .join(Article, UserArticleState.article_id == Article.id)
            .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
            .where(
                UserArticleState.user_id == user.id,
                UserArticleState.disliked_at.is_not(None),
            )
            .order_by(
                UserArticleState.disliked_at.desc(),
                UserArticleState.article_id.desc(),
            )
            .limit(100)
        )
        .all()
    )
    article_ids = [article.id for _, article, _ in rows]
    viewer_states = load_viewer_states(db, user.id, article_ids)
    origins = load_origins_by_article(db, article_ids)
    media = load_media_by_version(db, [version.id for _, _, version in rows])
    items = [
        {
            "article": serialize_card(
                article,
                version,
                origins.get(article.id, []),
                media.get(version.id, []),
                viewer_states.get(article.id, dict(DEFAULT_VIEWER_STATE)),
            ),
            "kind": "not_interested",
            "created_at": state.disliked_at.isoformat(),
        }
        for state, article, version in rows
    ]
    return {"items": items, "next_cursor": None, "has_more": False}
