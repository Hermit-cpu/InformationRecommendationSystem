"""推荐快照与全球要闻信息流。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ...core.idempotency import (
    canonical_request_hash,
    ensure_same_request,
    find_or_prepare,
    record_idempotency,
    require_key,
)
from ...db import get_db
from ...jobs import engine
from ...models.account import User
from ...models.catalog import Article, ArticleVersion
from ...models.feed import (
    AlgorithmConfig,
    FeedItem,
    FeedSnapshot,
    RuntimeConfig,
)
from ...models.jobs import Job
from ...models.personal import Favorite, UserArticleState, UserInterest
from ..cursors import decode_cursor, encode_cursor
from ..deps import current_user, session_context, write_guard
from ..problems import ProblemError
from ..serializers import (
    DEFAULT_VIEWER_STATE,
    load_media_by_version,
    load_origins_by_article,
    load_viewer_states,
    serialize_card,
)

router = APIRouter(
    tags=["feeds"], dependencies=[Depends(session_context), Depends(write_guard)]
)

PAGE_SIZE = 20
SCAN_BUDGET = 200

_ALGORITHM_API_NAMES = {
    "rule_based": "rule_based",
    "baseline": "rule_based",
    "content_based": "content_based",
    "content": "content_based",
    "hybrid": "hybrid",
}


def _job_display_state(job: Job | None) -> str:
    if job is None:
        return "failed"
    if job.state in ("succeeded", "failed"):
        return job.state
    if job.state in ("cancelled", "uncertain"):
        return "failed"
    if job.state in ("running", "cancel_requested"):
        return "running"
    return "queued"


def _hidden_for_user(
    db: DbSession, user_id: uuid.UUID
) -> set[uuid.UUID]:
    """当前用户负反馈的文章集合：即时隐藏、不重排。"""
    return set(
        db.execute(
            select(UserArticleState.article_id).where(
                UserArticleState.user_id == user_id,
                UserArticleState.disliked_at.is_not(None),
            )
        ).scalars()
    )


def _serialize_snapshot_page(
    db: DbSession,
    user: User,
    snapshot: FeedSnapshot,
    job: Job,
    cursor: str | None,
) -> dict:
    last_rank = 0
    if cursor:
        payload = decode_cursor(cursor)
        if payload.get("snapshot_id") != str(snapshot.id):
            raise ProblemError(
                400, "CURSOR_INVALID", "翻页游标与当前名单不匹配。"
            )
        expires_at = payload.get("expires_at")
        if isinstance(expires_at, str):
            try:
                if datetime.fromisoformat(expires_at) <= datetime.now(UTC):
                    raise ProblemError(
                        410, "SNAPSHOT_EXPIRED", "推荐名单已过期，请刷新。"
                    )
            except ValueError:
                raise ProblemError(
                    400, "CURSOR_INVALID", "翻页游标无法解析。"
                ) from None
        last_rank = int(payload.get("last_rank", 0))

    hidden = _hidden_for_user(db, user.id)
    rows = (
        db.execute(
            select(FeedItem, Article, ArticleVersion)
            .join(Article, FeedItem.article_id == Article.id)
            .join(
                ArticleVersion,
                FeedItem.article_version_id == ArticleVersion.id,
            )
            .where(
                FeedItem.snapshot_id == snapshot.id,
                FeedItem.rank > last_rank,
            )
            .order_by(FeedItem.rank)
            .limit(SCAN_BUDGET)
        )
        .all()
    )
    items = []
    collected = 0
    scanned_rank = last_rank
    last_included_rank = last_rank
    truncated = False
    for item, article, version in rows:
        scanned_rank = item.rank
        if article.display_status != "active" or article.id in hidden:
            continue  # 隐藏但不重排，游标越过被隐藏的 rank
        if collected >= PAGE_SIZE:
            # 当前条目属于下一页，游标必须停在上一条已返回的 rank
            truncated = True
            break
        items.append((item, article, version))
        collected += 1
        last_included_rank = item.rank
    if truncated:
        has_more = True
        cursor_rank = last_included_rank
    elif len(rows) == SCAN_BUDGET and rows:
        # 扫描预算用尽：允许本页为空或不足，但必须让客户端继续
        has_more = True
        cursor_rank = scanned_rank
    else:
        has_more = False
        cursor_rank = last_rank
    article_ids = [article.id for _, article, _ in items]
    viewer_states = load_viewer_states(db, user.id, article_ids)
    origins = load_origins_by_article(db, article_ids)
    media = load_media_by_version(db, [version.id for _, _, version in items])
    feed_items = [
        {
            "rank": item.rank,
            "article": serialize_card(
                article,
                version,
                origins.get(article.id, []),
                media.get(version.id, []),
                viewer_states.get(article.id, dict(DEFAULT_VIEWER_STATE)),
            ),
            "reasons": item.reasons or [],
            "components": item.components or {},
        }
        for item, article, version in items
    ]
    next_cursor = None
    if has_more:
        next_cursor = encode_cursor(
            {
                "snapshot_id": str(snapshot.id),
                "last_rank": cursor_rank,
                "expires_at": (
                    snapshot.expires_at.isoformat()
                    if snapshot.expires_at
                    else None
                ),
            }
        )
    warnings = []
    eligible_count = int((snapshot.input_manifest or {}).get("eligible_count", -1))
    if snapshot.kind == "personal" and eligible_count == 0:
        warnings.append(
            {"code": "NO_ELIGIBLE_UNREAD", "message": "当前可用的未读资讯不足。"}
        )
    config = db.get(AlgorithmConfig, snapshot.algorithm_config_id)
    actual_algorithm = (snapshot.input_manifest or {}).get(
        "algorithm"
    ) or (config.algorithm if config else "rule_based")
    profile_outdated = (
        snapshot.kind == "personal"
        and snapshot.profile_revision is not None
        and snapshot.profile_revision < user.preference_revision
    )
    return {
        "snapshot_id": str(snapshot.id),
        "state": _job_display_state(job),
        "generated_at": snapshot.generated_at.isoformat()
        if snapshot.generated_at
        else None,
        "profile_revision": snapshot.profile_revision or 0,
        "profile_outdated": profile_outdated,
        "algorithm": _ALGORITHM_API_NAMES.get(
            actual_algorithm, "rule_based"
        ),
        "data_digest": snapshot.data_digest,
        "items": feed_items,
        "next_cursor": next_cursor,
        "has_more": has_more,
        "unread_exhausted": snapshot.kind == "personal" and not has_more,
        "warnings": warnings,
    }


def _load_snapshot_job(db: DbSession, snapshot: FeedSnapshot) -> Job:
    return db.get(Job, snapshot.job_id)


def _expired(snapshot: FeedSnapshot) -> bool:
    return (
        snapshot.expires_at is not None
        and snapshot.expires_at <= datetime.now(UTC)
    )


@router.post("/me/recommendation-snapshots", status_code=202)
def create_recommendation_snapshot(
    request: Request,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    key = require_key(request)
    request_hash = canonical_request_hash(request)
    existing = find_or_prepare(
        db,
        user_id=user.id,
        operation="personal_snapshot",
        key=key,
        request_hash=request_hash,
    )
    if existing is not None:
        ensure_same_request(existing, request_hash)
        job = db.get(Job, existing.resource_id)
        if job is not None:
            return engine.serialize_job(job)
    interests = db.get(UserInterest, user.id)
    excluded_rows = db.execute(
        select(UserArticleState.article_id)
        .where(
            UserArticleState.user_id == user.id,
            (UserArticleState.is_read.is_(True))
            | (UserArticleState.disliked_at.is_not(None)),
        )
        .order_by(UserArticleState.updated_at.desc())
        .limit(2000)
    ).scalars()
    disliked_rows = db.execute(
        select(UserArticleState.article_id)
        .where(
            UserArticleState.user_id == user.id,
            UserArticleState.disliked_at.is_not(None),
        )
        .limit(2000)
    ).scalars()
    history_rows = db.execute(
        select(UserArticleState.article_id)
        .where(
            UserArticleState.user_id == user.id,
            UserArticleState.last_opened_at.is_not(None),
        )
        .order_by(UserArticleState.last_opened_at.desc())
        .limit(200)
    ).scalars()
    favorite_rows = db.execute(
        select(Favorite.article_id)
        .where(Favorite.user_id == user.id)
        .order_by(Favorite.created_at.desc())
        .limit(200)
    ).scalars()
    runtime = db.get(RuntimeConfig, 1)
    payload = {
        "user_id": str(user.id),
        "topic_codes": list(interests.topic_codes) if interests else [],
        "english_keywords": list(interests.english_keywords)
        if interests
        else [],
        "excluded_article_ids": [str(row) for row in excluded_rows],
        "disliked_article_ids": [str(row) for row in disliked_rows],
        "history_article_ids": [str(row) for row in history_rows],
        "favorite_article_ids": [str(row) for row in favorite_rows],
        "feature_model_id": str(runtime.active_feature_model_id)
        if runtime and runtime.active_feature_model_id
        else None,
        "algorithm_config_id": str(runtime.personal_algorithm_config_id)
        if runtime and runtime.personal_algorithm_config_id
        else None,
        "preference_revision": user.preference_revision,
    }
    job = engine.create_job(
        db,
        kind="personal_snapshot",
        access_scope="private",
        owner_user_id=user.id,
        requested_by=user.id,
        payload=payload,
    )
    record_idempotency(
        db,
        user_id=user.id,
        operation="personal_snapshot",
        key=key,
        request_hash=request_hash,
        resource_type="job",
        resource_id=job.id,
    )
    db.commit()
    return engine.serialize_job(job)


@router.get("/me/recommendation-snapshots/latest")
def latest_recommendation_snapshot(
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    snapshot = db.execute(
        select(FeedSnapshot)
        .join(Job, FeedSnapshot.job_id == Job.id)
        .where(
            FeedSnapshot.kind == "personal",
            FeedSnapshot.user_id == user.id,
            Job.state == "succeeded",
            FeedSnapshot.generated_at.is_not(None),
        )
        .order_by(FeedSnapshot.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    if snapshot is None or _expired(snapshot):
        raise ProblemError(
            404, "RECOMMENDATION_NOT_READY", "暂无可用推荐名单，请先刷新推荐。"
        )
    job = _load_snapshot_job(db, snapshot)
    return _serialize_snapshot_page(db, user, snapshot, job, None)


@router.get("/me/recommendation-snapshots/{snapshot_id}")
def get_recommendation_snapshot(
    snapshot_id: uuid.UUID,
    cursor: str | None = None,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    snapshot = db.get(FeedSnapshot, snapshot_id)
    if snapshot is None or snapshot.user_id != user.id:
        raise ProblemError(404, "SNAPSHOT_NOT_FOUND", "推荐名单不存在。")
    if _expired(snapshot):
        raise ProblemError(410, "SNAPSHOT_EXPIRED", "推荐名单已过期，请刷新。")
    job = _load_snapshot_job(db, snapshot)
    return _serialize_snapshot_page(db, user, snapshot, job, cursor)


@router.get("/feeds/world")
def world_feed(
    cursor: str | None = None,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    if cursor:
        payload = decode_cursor(cursor)
        try:
            snapshot_id = uuid.UUID(str(payload.get("snapshot_id", "")))
        except ValueError:
            raise ProblemError(400, "CURSOR_INVALID", "翻页游标无法解析。") from None
        snapshot = db.get(FeedSnapshot, snapshot_id)
        if snapshot is None or snapshot.kind != "world":
            raise ProblemError(
                400, "CURSOR_INVALID", "翻页游标不属于全球要闻名单。"
            )
        if _expired(snapshot):
            raise ProblemError(
                410, "SNAPSHOT_EXPIRED", "全球要闻名单已过期，请刷新。"
            )
    else:
        snapshot = db.execute(
            select(FeedSnapshot)
            .join(Job, FeedSnapshot.job_id == Job.id)
            .where(
                FeedSnapshot.kind == "world",
                Job.state == "succeeded",
                FeedSnapshot.generated_at.is_not(None),
            )
            .order_by(FeedSnapshot.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
    if snapshot is None or _expired(snapshot):
        raise ProblemError(
            503,
            "FEED_NOT_READY",
            "暂无可用的全球要闻名单，请稍后刷新。",
            headers={"retry-after": "30"},
        )
    job = _load_snapshot_job(db, snapshot)
    return _serialize_snapshot_page(db, user, snapshot, job, cursor)
