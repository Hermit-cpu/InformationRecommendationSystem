"""world 要闻快照生成：有效精选在前，其余按时间自动生成。

阶段4的诚实边界：这是规则基线（时间序 + 编辑精选），
不是训练得到的推荐算法；reasons 如实说明排序依据。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from ..core.security import sha256_hex
from ..models.catalog import Article, ArticleOrigin, ArticleVersion, Source
from ..models.feed import (
    AlgorithmConfig,
    Curation,
    FeedItem,
    FeedSnapshot,
    RuntimeConfig,
)
from ..models.jobs import Job
from ..reco.popularity import popularity_scores

WORLD_SNAPSHOT_TTL = timedelta(hours=24)
WORLD_MAX_ITEMS = 60
WORLD_SOURCE_CAP = 6
WORLD_CANDIDATE_LIMIT = 400
WORLD_ALGORITHM_NOTE = "rule-baseline-v1"


def _recency_score(article: Article, version: ArticleVersion, now: datetime) -> float:
    anchor = version.published_at or article.first_seen_at
    if anchor.tzinfo is None:
        anchor = anchor.replace(tzinfo=UTC)
    age_hours = max((now - anchor).total_seconds() / 3600.0, 0.0)
    return max(0.0, 1.0 - age_hours / 168.0)


def generate_world_snapshot(db: DbSession, job: Job) -> dict:
    now = datetime.now(UTC)
    runtime = db.get(RuntimeConfig, 1)
    config = None
    if runtime is not None and runtime.world_algorithm_config_id is not None:
        config = db.get(AlgorithmConfig, runtime.world_algorithm_config_id)
    if config is None:
        return {
            "state": "failed",
            "error_code": "ALGORITHM_CONFIG_MISSING",
            "sanitized_detail": {"reason": "缺少可用的要闻算法配置"},
        }

    curations = (
        db.execute(
            select(Curation, Article)
            .join(Article, Curation.article_id == Article.id)
            .where(
                Curation.withdrawn_at.is_(None),
                Curation.starts_at <= now,
                (Curation.ends_at.is_(None)) | (Curation.ends_at > now),
                Article.display_status == "active",
                Article.current_version_id.is_not(None),
            )
            .order_by(Curation.priority, Curation.id)
        )
        .all()
    )

    auto_rows = (
        db.execute(
            select(Article, ArticleVersion)
            .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
            .where(Article.display_status == "active")
            .order_by(
                ArticleVersion.published_at.desc().nullslast(),
                Article.first_seen_at.desc(),
                Article.id.desc(),
            )
            .limit(WORLD_CANDIDATE_LIMIT)
        )
        .all()
    )

    by_article = {article.id: (article, version) for article, version in auto_rows}
    for curation, article in curations:
        if article.id not in by_article:
            version = db.get(ArticleVersion, article.current_version_id)
            if version is not None:
                by_article[article.id] = (article, version)

    active_sources = db.scalar(
        select(func.count(Source.id)).where(
            Source.enabled.is_(True), Source.id.is_not(None)
        )
    ) or 0
    source_by_article: dict = {}
    if auto_rows:
        for article_id, source_id in db.execute(
            select(ArticleOrigin.article_id, ArticleOrigin.source_id)
            .where(
                ArticleOrigin.article_id.in_(
                    [article.id for article, _ in auto_rows]
                )
            )
            .order_by(ArticleOrigin.first_seen_at, ArticleOrigin.id)
        ).all():
            source_by_article.setdefault(article_id, source_id)
    per_source_cap = (
        min(
            WORLD_SOURCE_CAP * 2,
            max(4, WORLD_MAX_ITEMS // max(active_sources, 1)),
        )
        if active_sources > 1
        else None
    )
    source_counts: dict = defaultdict(int)
    popularity, popularity_available = popularity_scores(
        db, [article.id for article, _ in auto_rows], 7
    )

    ordered: list[tuple[Article, ArticleVersion, dict, list[dict], object]] = []
    seen: set = set()
    for curation, article in curations:
        pair = by_article.get(article.id)
        if pair is None or article.id in seen:
            continue
        seen.add(article.id)
        article_row, version = pair
        recency = _recency_score(article_row, version, now)
        popular = popularity.get(article_row.id, 0.0)
        reasons = [
            {
                "code": "editorial_selection",
                "message": "管理员精选的要闻",
                "basis": {"curation_id": str(curation.id)},
            }
        ]
        if popular > 0:
            reasons.append(
                {
                    "code": "popularity",
                    "message": "近期站内阅读热度较高",
                    "basis": {"score": round(popular, 6)},
                }
            )
        ordered.append(
            (
                article_row,
                version,
                {
                    "recency": round(recency, 6),
                    "popularity": round(popular, 6),
                    "curation": True,
                    "curation_id": str(curation.id),
                },
                reasons,
                curation.id,
            )
        )
    for article, version in auto_rows:
        if article.id in seen:
            continue
        source_id = source_by_article.get(article.id)
        if (
            per_source_cap is not None
            and source_id is not None
            and source_counts[source_id] >= per_source_cap
        ):
            continue
        seen.add(article.id)
        if source_id is not None:
            source_counts[source_id] += 1
        recency = _recency_score(article, version, now)
        popular = popularity.get(article.id, 0.0)
        reasons = [
            {
                "code": "recency",
                "message": "按发布时间自动纳入",
                "basis": {
                    "published_at": version.published_at.isoformat()
                    if version.published_at
                    else None,
                    "first_seen_at": article.first_seen_at.isoformat(),
                },
            }
        ]
        if popular > 0:
            reasons.append(
                {
                    "code": "popularity",
                    "message": "近期站内阅读热度较高",
                    "basis": {"score": round(popular, 6)},
                }
            )
        ordered.append(
            (
                article,
                version,
                {
                    "recency": round(recency, 6),
                    "popularity": round(popular, 6),
                    "curation": False,
                },
                reasons,
                None,
            )
        )

    digest_source = ",".join(str(version.id) for _, version, _, _, _ in ordered[:50])
    snapshot = FeedSnapshot(
        kind="world",
        user_id=None,
        job_id=job.id,
        algorithm_config_id=config.id,
        profile_revision=None,
        input_manifest={
            "generator": WORLD_ALGORITHM_NOTE,
            "curated_count": len(curations),
            "candidate_count": len(auto_rows),
            "source_cap": per_source_cap,
            "popularity_available": popularity_available,
            "honest_note": "公共要闻：时间序+精选+站内热度，未使用个人画像",
        },
        data_digest=sha256_hex(digest_source)[:32],
        generated_at=now,
        expires_at=now + WORLD_SNAPSHOT_TTL,
    )
    db.add(snapshot)
    db.flush()
    for rank, (article, version, components, reasons, curation_id) in enumerate(
        ordered[:WORLD_MAX_ITEMS], start=1
    ):
        db.add(
            FeedItem(
                snapshot_id=snapshot.id,
                rank=rank,
                article_id=article.id,
                article_version_id=version.id,
                score=(
                    0.5 * float(components.get("recency", 0.0))
                    + 0.15 * float(components.get("popularity", 0.0))
                    + (1.0 if components.get("curation") else 0.0)
                ),
                components=components,
                reasons=reasons,
                curation_id=curation_id,
            )
        )
    db.commit()
    return {
        "state": "succeeded",
        "result_ref": {"snapshot_id": str(snapshot.id)},
    }
