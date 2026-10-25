"""个人推荐快照：规则基线、TF-IDF 内容推荐与加权混合。

阶段5边界：
- 内容相关度只使用英文标题/摘要和主动兴趣/历史/收藏，不使用笔记或 AI 对话；
- MIND 不能证明收藏、负反馈或新鲜度效果；
- 缺失特征、零向量、冷启动按记录规则回退，不伪装成正常内容推荐。
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from ..core.security import sha256_hex
from ..models.catalog import Article, ArticleOrigin, ArticleVersion, Source
from ..models.feed import (
    AlgorithmConfig,
    FeatureModel,
    FeedItem,
    FeedSnapshot,
    RuntimeConfig,
)
from ..models.jobs import Job
from ..reco.features import feature_model_from_row
from ..reco.popularity import popularity_scores
from ..reco.text import article_text, combine, cosine, vectorize

PERSONAL_MAX_ITEMS = 60
PERSONAL_SNAPSHOT_TTL = timedelta(hours=24)
DEFAULT_WEIGHTS = {
    "relevance": 0.55,
    "popularity": 0.15,
    "freshness": 0.30,
    "similar_dislike": 0.20,
}
DEFAULT_PARAMETERS = {
    "max_items": PERSONAL_MAX_ITEMS,
    "freshness_half_life_hours": 72,
    "popularity_window_days": 7,
    "exploration_ratio": 0.10,
    "source_cap": None,
    "weights": DEFAULT_WEIGHTS,
}


def _params(config: AlgorithmConfig | None) -> dict:
    raw = dict(DEFAULT_PARAMETERS)
    if config is not None:
        raw.update(config.parameters or {})
    weights = dict(DEFAULT_WEIGHTS)
    weights.update((raw.get("weights") or {}))
    raw["weights"] = weights
    return raw


def _ids(payload: dict, key: str) -> list[uuid.UUID]:
    values = []
    for value in payload.get(key, []) or []:
        try:
            values.append(uuid.UUID(str(value)))
        except (ValueError, TypeError):
            continue
    return values


def _match_interests(
    version: ArticleVersion,
    topic_codes: set[str],
    keywords: list[str],
) -> tuple[list[str], list[str]]:
    matched_topics = (
        [version.category_code]
        if version.category_code and version.category_code in topic_codes
        else []
    )
    haystack = f"{version.title}\n{version.summary or ''}".lower()
    matched_keywords = [
        keyword for keyword in keywords if keyword.lower() in haystack
    ]
    return matched_topics, matched_keywords


def _load_versions(
    db: DbSession, article_ids: list[uuid.UUID]
) -> list[tuple[Article, ArticleVersion]]:
    if not article_ids:
        return []
    return db.execute(
        select(Article, ArticleVersion)
        .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
        .where(
            Article.id.in_(article_ids),
            Article.display_status == "active",
        )
    ).all()


def _freshness(
    article: Article,
    version: ArticleVersion,
    now: datetime,
    half_life_hours: float,
) -> tuple[float, str]:
    anchor = version.published_at or article.first_seen_at
    kind = "published_at" if version.published_at else "first_seen_at"
    if anchor.tzinfo is None:
        anchor = anchor.replace(tzinfo=UTC)
    age_hours = max((now - anchor).total_seconds() / 3600.0, 0.0)
    if half_life_hours <= 0:
        return 0.0, kind
    return 0.5 ** (age_hours / half_life_hours), kind


def _reason(code: str, message: str, **basis) -> dict:
    return {"code": code, "message": message, "basis": basis}


def _source_map(
    db: DbSession, article_ids: list[uuid.UUID]
) -> dict[uuid.UUID, uuid.UUID]:
    if not article_ids:
        return {}
    mapping: dict[uuid.UUID, uuid.UUID] = {}
    for article_id, source_id in db.execute(
        select(ArticleOrigin.article_id, ArticleOrigin.source_id)
        .where(ArticleOrigin.article_id.in_(article_ids))
        .order_by(ArticleOrigin.first_seen_at, ArticleOrigin.id)
    ).all():
        mapping.setdefault(article_id, source_id)
    return mapping


def _select_with_orchestration(
    infos: list[dict],
    *,
    max_items: int,
    exploration_target: int,
    topic_codes: set[str],
    source_cap: int | None,
) -> list[dict]:
    selected: list[dict] = []
    selected_ids: set = set()
    source_counts: Counter = Counter()
    last_topic = None
    topic_run = 0

    def source_allowed(info: dict) -> bool:
        return (
            source_cap is None
            or info["source_id"] is None
            or source_counts[info["source_id"]] < source_cap
        )

    def add(info: dict, *, exploration: bool = False) -> None:
        nonlocal last_topic, topic_run
        if exploration:
            info["exploration"] = True
            info["reasons"] = [
                _reason(
                    "exploration",
                    "跨主题拓展阅读",
                    topic_code=info["topic_code"],
                )
            ] + info["reasons"]
        selected.append(info)
        selected_ids.add(info["article"].id)
        if info["source_id"] is not None:
            source_counts[info["source_id"]] += 1
        if info["topic_code"] == last_topic:
            topic_run += 1
        else:
            last_topic = info["topic_code"]
            topic_run = 1

    explored = 0
    for info in infos:
        if len(selected) >= max_items:
            break
        position = len(selected) + 1
        if position % 10 == 0 and explored < exploration_target:
            alternative = next(
                (
                    candidate
                    for candidate in infos
                    if candidate["article"].id not in selected_ids
                    and candidate["topic_code"] not in topic_codes
                    and source_allowed(candidate)
                ),
                None,
            )
            if alternative is not None:
                add(alternative, exploration=True)
                explored += 1
                continue
        if not source_allowed(info):
            continue
        if topic_run >= 2 and info["topic_code"] == last_topic:
            continue
        add(info)

    # 严格编排不够时放宽主题连续限制，但仍尽量保留来源上限
    for info in infos:
        if len(selected) >= max_items:
            break
        if info["article"].id in selected_ids:
            continue
        if not source_allowed(info):
            continue
        add(info)
    for info in infos:
        if len(selected) >= max_items:
            break
        if info["article"].id in selected_ids:
            continue
        add(info)
    return selected


def generate_personal_snapshot(db: DbSession, job: Job) -> dict:
    payload = job.payload or {}
    if job.owner_user_id is None:
        return {
            "state": "failed",
            "error_code": "PAYLOAD_INVALID",
            "sanitized_detail": {"reason": "缺少任务所有者"},
        }

    runtime = db.get(RuntimeConfig, 1)
    config_id = payload.get("algorithm_config_id") or (
        runtime.personal_algorithm_config_id if runtime else None
    )
    config = db.get(AlgorithmConfig, uuid.UUID(str(config_id))) if config_id else None
    if config is None:
        return {
            "state": "failed",
            "error_code": "ALGORITHM_CONFIG_MISSING",
            "sanitized_detail": {"reason": "缺少可用的个人推荐算法配置"},
        }
    params = _params(config)
    algorithm = config.algorithm
    fallback_reason = None

    feature_model = None
    if algorithm in ("content_based", "hybrid"):
        model_id = payload.get("feature_model_id") or (
            runtime.active_feature_model_id if runtime else None
        )
        if model_id:
            candidate_model = db.get(FeatureModel, uuid.UUID(str(model_id)))
            if candidate_model is not None and candidate_model.status == "ready":
                feature_model = candidate_model
        if feature_model is None:
            fallback_reason = "feature_model_missing"
            algorithm = "rule_based"

    topic_codes = set(payload.get("topic_codes", []) or [])
    keywords = [str(value) for value in payload.get("english_keywords", []) or []]
    excluded_ids = set(_ids(payload, "excluded_article_ids"))
    disliked_ids = _ids(payload, "disliked_article_ids")
    history_ids = _ids(payload, "history_article_ids")
    favorite_ids = _ids(payload, "favorite_article_ids")
    profile_revision = int(payload.get("preference_revision", 0))
    max_items = max(1, min(int(params.get("max_items", 60)), PERSONAL_MAX_ITEMS))

    now = datetime.now(UTC)
    rows = db.execute(
        select(Article, ArticleVersion)
        .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
        .where(Article.display_status == "active")
        .order_by(
            ArticleVersion.published_at.desc().nullslast(),
            Article.first_seen_at.desc(),
            Article.id.desc(),
        )
        .limit(2000)
    ).all()
    candidates = [
        (article, version)
        for article, version in rows
        if article.id not in excluded_ids
    ]

    model = feature_model_from_row(feature_model) if feature_model else None
    vectors = {
        article.id: vectorize(article_text(version.title, version.summary), model)
        if model
        else {}
        for article, version in candidates
    }

    profile_parts: list[tuple[dict[int, float], float]] = []
    profile_sources = {"interests": 0, "history": 0, "favorites": 0}
    if model:
        keyword_doc = " ".join(keywords + sorted(topic_codes))
        keyword_vector = vectorize(keyword_doc, model)
        if keyword_vector:
            profile_parts.append((keyword_vector, 1.0))
            profile_sources["interests"] = 1
        for article, version in _load_versions(db, history_ids):
            vector = vectorize(article_text(version.title, version.summary), model)
            if vector:
                profile_parts.append((vector, 0.5))
                profile_sources["history"] += 1
        for article, version in _load_versions(db, favorite_ids):
            vector = vectorize(article_text(version.title, version.summary), model)
            if vector:
                profile_parts.append((vector, 1.0))
                profile_sources["favorites"] += 1
    profile_vector = combine(profile_parts)
    cold_start = not profile_vector and not topic_codes and not keywords

    disliked_vectors = [
        vectorize(article_text(version.title, version.summary), model)
        for _article, version in _load_versions(db, disliked_ids)
    ] if model else []

    popularity, popularity_available = popularity_scores(
        db,
        [article.id for article, _ in candidates],
        int(params.get("popularity_window_days", 7)),
    )
    source_map = _source_map(db, [article.id for article, _ in candidates])
    active_sources = db.scalar(
        select(func.count(Source.id)).where(
            Source.enabled.is_(True), Source.id.is_not(None)
        )
    ) or 0
    source_cap = params.get("source_cap")
    if source_cap is None and active_sources > 1:
        source_cap = min(12, max(3, max_items // active_sources))
    half_life = float(params.get("freshness_half_life_hours", 72))
    weights = params["weights"]

    infos: list[dict] = []
    for article, version in candidates:
        matched_topics, matched_keywords = _match_interests(
            version, topic_codes, keywords
        )
        topic_match = 1.0 if matched_topics else 0.0
        keyword_match = min(len(matched_keywords), 3) / 3.0
        relevance = cosine(profile_vector, vectors.get(article.id, {}))
        freshness, anchor_kind = _freshness(article, version, now, half_life)
        popularity_score = popularity.get(article.id, 0.0)
        similar_dislike = max(
            (
                cosine(vectors.get(article.id, {}), disliked)
                for disliked in disliked_vectors
            ),
            default=0.0,
        )
        exploration_penalty = 0.0
        if algorithm == "rule_based":
            score = (
                freshness
                + 0.5 * topic_match
                + 0.3 * keyword_match
            )
            components = {
                "recency": round(freshness, 6),
                "matched_topics": matched_topics,
                "matched_keywords": matched_keywords,
                "anchor_kind": anchor_kind,
            }
            reasons = [
                _reason(
                    "matched_topic",
                    "匹配你关注的主题",
                    topic_code=code,
                )
                for code in matched_topics
            ] + [
                _reason(
                    "matched_keyword",
                    "命中你设置的英文关键词",
                    keyword=keyword,
                )
                for keyword in matched_keywords[:3]
            ]
            if not reasons:
                reasons = [
                    _reason(
                        "recency",
                        "按时间纳入的最新资讯",
                        preference_revision=profile_revision,
                    )
                ]
        else:
            effective_weights = dict(weights)
            if not profile_vector:
                effective_weights["relevance"] = 0.0
                effective_weights["freshness"] = 0.65
                effective_weights["popularity"] = 0.35
            if algorithm == "content_based":
                score = (
                    relevance
                    + 0.15 * topic_match
                    + 0.05 * keyword_match
                )
                if not profile_vector:
                    score = 0.4 * freshness + 0.2 * popularity_score
                components = {
                    "relevance": round(relevance, 6),
                    "topic_match": round(topic_match, 6),
                    "keyword_match": round(keyword_match, 6),
                    "freshness": round(freshness, 6),
                    "anchor_kind": anchor_kind,
                    "cold_start": not profile_vector,
                    "effective_weights": {"relevance": 1.0},
                }
            else:
                score = (
                    effective_weights["relevance"] * relevance
                    + effective_weights["popularity"] * popularity_score
                    + effective_weights["freshness"] * freshness
                    - effective_weights["similar_dislike"] * similar_dislike
                )
                components = {
                    "relevance": round(relevance, 6),
                    "popularity": round(popularity_score, 6),
                    "freshness": round(freshness, 6),
                    "similar_dislike": round(similar_dislike, 6),
                    "anchor_kind": anchor_kind,
                    "cold_start": not profile_vector,
                    "effective_weights": {
                        key: round(value, 4)
                        for key, value in effective_weights.items()
                    },
                }
            reasons = []
            if relevance > 0:
                reasons.append(
                    _reason(
                        "content_similarity",
                        "与你的兴趣内容相近",
                        cosine=round(relevance, 6),
                        profile_revision=profile_revision,
                    )
                )
            reasons.extend(
                _reason(
                    "matched_topic",
                    "匹配你关注的主题",
                    topic_code=code,
                )
                for code in matched_topics
            )
            reasons.extend(
                _reason(
                    "matched_keyword",
                    "命中你设置的英文关键词",
                    keyword=keyword,
                )
                for keyword in matched_keywords[:3]
            )
            if popularity_score > 0:
                reasons.append(
                    _reason(
                        "popularity",
                        "近期站内阅读热度较高",
                        score=round(popularity_score, 6),
                    )
                )
            if not reasons:
                reasons.append(
                    _reason(
                        "recency",
                        "按时间纳入的最新资讯",
                        preference_revision=profile_revision,
                    )
                )
        components.update(
            {
                "base_score": round(score, 6),
                "algorithm": algorithm,
                "exploration_penalty": exploration_penalty,
                "cold_start": cold_start,
            }
        )
        infos.append(
            {
                "article": article,
                "version": version,
                "score": score,
                "components": components,
                "reasons": reasons,
                "source_id": source_map.get(article.id),
                "topic_code": version.category_code,
                "exploration": False,
            }
        )

    infos.sort(
        key=lambda info: (
            -info["score"],
            -(
                info["version"].published_at
                or info["article"].first_seen_at
            ).timestamp(),
            str(info["article"].id),
        )
    )
    exploration_target = int(max_items * float(params.get("exploration_ratio", 0.1)))
    selected = _select_with_orchestration(
        infos,
        max_items=max_items,
        exploration_target=exploration_target,
        topic_codes=topic_codes,
        source_cap=source_cap,
    )
    for rank, info in enumerate(selected, start=1):
        info["components"]["final_rank"] = rank
        info["components"]["source_id"] = (
            str(info["source_id"]) if info["source_id"] else None
        )
        info["components"]["exploration"] = bool(info["exploration"])
    explored_count = sum(1 for info in selected if info["exploration"])

    digest_source = ",".join(
        str(info["version"].id) for info in selected
    )
    snapshot = FeedSnapshot(
        kind="personal",
        user_id=job.owner_user_id,
        job_id=job.id,
        algorithm_config_id=config.id,
        feature_model_id=feature_model.id if feature_model else None,
        profile_revision=profile_revision,
        input_manifest={
            "algorithm": algorithm,
            "requested_algorithm": config.algorithm,
            "algorithm_config_id": str(config.id),
            "feature_model_id": str(feature_model.id) if feature_model else None,
            "feature_hash": feature_model.feature_hash if feature_model else None,
            "topic_codes": sorted(topic_codes),
            "english_keywords": keywords,
            "excluded_count": len(excluded_ids),
            "disliked_count": len(disliked_ids),
            "history_count": len(history_ids),
            "favorite_count": len(favorite_ids),
            "profile_sources": profile_sources,
            "cold_start": cold_start,
            "profile_vector_size": len(profile_vector),
            "candidate_count": len(candidates),
            "eligible_count": len(infos),
            "popularity_available": popularity_available,
            "source_cap": source_cap,
            "exploration_target": exploration_target,
            "exploration_count": explored_count,
            "weights": weights,
            "parameters": {
                "max_items": max_items,
                "freshness_half_life_hours": half_life,
                "popularity_window_days": int(
                    params.get("popularity_window_days", 7)
                ),
                "exploration_ratio": float(
                    params.get("exploration_ratio", 0.1)
                ),
            },
            "fallback_reason": fallback_reason,
            "generator": f"phase5-{algorithm}-v1",
            "honest_note": (
                "内容相关度使用英文标题/摘要的TF-IDF；"
                "未使用笔记或AI对话，MIND不能证明收藏、负反馈或新鲜度效果"
            ),
        },
        data_digest=sha256_hex(digest_source)[:32],
        generated_at=now,
        expires_at=now + PERSONAL_SNAPSHOT_TTL,
    )
    db.add(snapshot)
    db.flush()
    for rank, info in enumerate(selected, start=1):
        db.add(
            FeedItem(
                snapshot_id=snapshot.id,
                rank=rank,
                article_id=info["article"].id,
                article_version_id=info["version"].id,
                score=float(info["score"]),
                components=info["components"],
                reasons=info["reasons"],
            )
        )
    db.commit()
    return {
        "state": "succeeded",
        "result_ref": {
            "snapshot_id": str(snapshot.id),
            "eligible_count": len(infos),
            "algorithm": algorithm,
            "exploration_count": explored_count,
        },
    }
