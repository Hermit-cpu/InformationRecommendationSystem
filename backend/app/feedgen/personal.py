"""个人推荐快照生成：阶段4规则基线。

诚实边界：按冻结输入（兴趣主题、关键词、排除集）做规则匹配 + 时间排序；
未使用 TF-IDF 或训练模型，跨主题探索将在阶段5接入。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ..core.security import sha256_hex
from ..models.catalog import Article, ArticleVersion
from ..models.feed import (
    AlgorithmConfig,
    FeedItem,
    FeedSnapshot,
    RuntimeConfig,
)
from ..models.jobs import Job

PERSONAL_MAX_ITEMS = 60
PERSONAL_SNAPSHOT_TTL = timedelta(hours=24)


def _match_interests(
    version: ArticleVersion,
    topic_codes: list[str],
    keywords: list[str],
) -> tuple[list[str], list[str]]:
    matched_topics: list[str] = []
    if version.category_code and version.category_code in topic_codes:
        matched_topics.append(version.category_code)
    haystack = f"{version.title}\n{version.summary or ''}".lower()
    matched_keywords = [
        keyword
        for keyword in keywords
        if keyword.lower() in haystack
    ]
    return matched_topics, matched_keywords


def generate_personal_snapshot(db: DbSession, job: Job) -> dict:
    payload = job.payload or {}
    user_id_raw = payload.get("user_id")
    if not user_id_raw:
        return {
            "state": "failed",
            "error_code": "PAYLOAD_INVALID",
            "sanitized_detail": {"reason": "缺少 user_id"},
        }

    runtime = db.get(RuntimeConfig, 1)
    config = None
    if runtime is not None and runtime.personal_algorithm_config_id is not None:
        config = db.get(AlgorithmConfig, runtime.personal_algorithm_config_id)
    if config is None:
        return {
            "state": "failed",
            "error_code": "ALGORITHM_CONFIG_MISSING",
            "sanitized_detail": {"reason": "缺少可用的个人推荐算法配置"},
        }

    now = datetime.now(UTC)
    topic_codes: list[str] = payload.get("topic_codes", [])
    keywords: list[str] = payload.get("english_keywords", [])
    excluded: set[str] = set(payload.get("excluded_article_ids", []))
    profile_revision = int(payload.get("preference_revision", 0))

    import uuid as uuid_module

    excluded_ids = [
        uuid_module.UUID(value) for value in excluded if value
    ]

    rows = (
        db.execute(
            select(Article, ArticleVersion)
            .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
            .where(Article.display_status == "active")
            .order_by(
                ArticleVersion.published_at.desc().nullslast(),
                Article.first_seen_at.desc(),
                Article.id.desc(),
            )
            .limit(400)
        )
        .all()
    )

    scored: list[tuple[float, Article, ArticleVersion, dict, list[dict]]] = []
    for article, version in rows:
        if str(article.id) in excluded or article.id in excluded_ids:
            continue
        matched_topics, matched_keywords = _match_interests(
            version, topic_codes, keywords
        )
        anchor = version.published_at or article.first_seen_at
        if anchor.tzinfo is None:
            anchor = anchor.replace(tzinfo=UTC)
        age_hours = max((now - anchor).total_seconds() / 3600.0, 0.0)
        recency = max(0.0, 1.0 - age_hours / 168.0)
        score = recency + 0.5 * len(matched_topics) + 0.3 * min(
            len(matched_keywords), 3
        )
        components = {
            "recency": round(recency, 6),
            "matched_topics": matched_topics,
            "matched_keywords": matched_keywords,
            "honest_note": "阶段4规则基线：兴趣规则匹配+时间排序",
        }
        reasons: list[dict] = []
        for code in matched_topics:
            reasons.append(
                {
                    "code": "matched_topic",
                    "message": "匹配你关注的主题",
                    "basis": {"topic_code": code},
                }
            )
        for keyword in matched_keywords[:3]:
            reasons.append(
                {
                    "code": "matched_keyword",
                    "message": "命中你设置的英文关键词",
                    "basis": {"keyword": keyword},
                }
            )
        if not reasons:
            reasons.append(
                {
                    "code": "recency",
                    "message": "按时间纳入的最新资讯",
                    "basis": {"preference_revision": profile_revision},
                }
            )
        scored.append((score, article, version, components, reasons))

    def _sort_key(item: tuple[float, Article, ArticleVersion, dict, list[dict]]):
        score, article, version, _, _ = item
        anchor = version.published_at or article.first_seen_at
        return (-score, -anchor.timestamp(), str(article.id))

    scored.sort(key=_sort_key)
    selected = scored[:PERSONAL_MAX_ITEMS]

    digest_source = ",".join(str(version.id) for _, _, version, _, _ in selected)
    snapshot = FeedSnapshot(
        kind="personal",
        user_id=job.owner_user_id,
        job_id=job.id,
        algorithm_config_id=config.id,
        profile_revision=profile_revision,
        input_manifest={
            "topic_codes": topic_codes,
            "english_keywords": keywords,
            "excluded_count": len(excluded),
            "candidate_count": len(rows),
            "eligible_count": len(scored),
            "generator": "rule-baseline-v1",
            "honest_note": "阶段4规则基线，未使用训练模型与探索编排",
        },
        data_digest=sha256_hex(digest_source)[:32],
        generated_at=now,
        expires_at=now + PERSONAL_SNAPSHOT_TTL,
    )
    db.add(snapshot)
    db.flush()
    for rank, (score, article, version, components, reasons) in enumerate(
        selected, start=1
    ):
        db.add(
            FeedItem(
                snapshot_id=snapshot.id,
                rank=rank,
                article_id=article.id,
                article_version_id=version.id,
                score=float(score),
                components=components,
                reasons=reasons,
            )
        )
    db.commit()
    return {
        "state": "succeeded",
        "result_ref": {
            "snapshot_id": str(snapshot.id),
            "eligible_count": len(scored),
        },
    }
