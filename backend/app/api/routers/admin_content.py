"""管理端：资讯管理、算法配置、运行配置、精选与实验占位。"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from ...core.security import sha256_hex
from ...db import get_db
from ...models.account import User
from ...models.catalog import Article, ArticleOrigin, ArticleVersion, Source
from ...models.feed import AlgorithmConfig, Curation, FeatureModel, RuntimeConfig
from ...models.jobs import Job
from ...reco.features import build_feature_model
from ..deps import require_admin
from ..etag import current_revision_from_if_match
from ..etag_builders import article_etag, curation_etag, runtime_etag
from ..problems import ProblemError
from ..serializers import (
    DEFAULT_VIEWER_STATE,
    load_media_by_version,
    load_origins_by_article,
    serialize_card,
)
from .admin_common import admin_router, audit_event

router = admin_router()


class DisplayStateInput(BaseModel):
    display_state: str
    reason: str | None = None


def _serialize_admin_article(
    db: DbSession, article: Article, version: ArticleVersion
) -> dict:
    viewer = dict(DEFAULT_VIEWER_STATE)
    origins = load_origins_by_article(db, [article.id])
    media = load_media_by_version(db, [version.id])
    origin_count = db.scalar(
        select(func.count(ArticleOrigin.id)).where(
            ArticleOrigin.article_id == article.id
        )
    )
    return {
        "article": serialize_card(
            article, version, origins.get(article.id, []),
            media.get(version.id, []), viewer,
        ),
        "display_state": article.display_status,
        "reason": article.withdrawn_reason,
        "revision": article.revision,
        "etag": article_etag(article),
        "origin_count": origin_count,
    }


@router.get("/admin/articles")
def admin_articles(
    q: str | None = None,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    keyword = str(q or "").strip()
    if keyword:
        rows = db.execute(
            select(Article, ArticleVersion)
            .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
            .where(
                Article.current_version_id.is_not(None),
                ArticleVersion.title.icontains(keyword),
            )
            .order_by(Article.first_seen_at.desc())
            .limit(100)
        ).all()
    else:
        rows = db.execute(
            select(Article, ArticleVersion)
            .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
            .where(Article.current_version_id.is_not(None))
            .order_by(Article.first_seen_at.desc())
            .limit(100)
        ).all()
    return [_serialize_admin_article(db, article, version) for article, version in rows]


@router.get("/admin/articles/{article_id}/origins")
def article_origins(
    article_id: uuid.UUID,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    article = db.get(Article, article_id)
    if article is None:
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在。")
    rows = db.execute(
        select(ArticleOrigin, Source)
        .join(Source, ArticleOrigin.source_id == Source.id)
        .where(ArticleOrigin.article_id == article.id)
    ).all()
    return [
        {
            "source_id": str(source.id),
            "source_name": source.name,
            "url": origin.original_url,
            # 出处关系（转载/独立报道）属于阶段5相似度能力，当前不伪造。
            "relationship": "unverified",
        }
        for origin, source in rows
    ]


@router.patch("/admin/articles/{article_id}/display-state")
def set_display_state(
    article_id: uuid.UUID,
    body: DisplayStateInput,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    if body.display_state not in ("active", "withdrawn"):
        raise ProblemError(422, "DISPLAY_STATE_INVALID", "状态只支持 active/withdrawn。")
    article = db.get(Article, article_id)
    if article is None:
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在。")
    current_revision_from_if_match(
        request, article.revision, "article", str(article.id)
    )
    article.display_status = body.display_state
    article.withdrawn_at = datetime.now(UTC) if body.display_state == "withdrawn" else None
    article.withdrawn_reason = body.reason if body.display_state == "withdrawn" else None
    article.revision += 1
    audit_event(
        db,
        admin,
        "article.display_state_changed",
        "article",
        str(article.id),
        {"display_state": body.display_state, "reason": body.reason or ""},
        request,
    )
    db.commit()
    version = db.get(ArticleVersion, article.current_version_id)
    return _serialize_admin_article(db, article, version)


class AlgorithmConfigInput(BaseModel):
    algorithm: str
    parameters: dict = Field(default_factory=dict)


def _serialize_algorithm_config(
    db: DbSession, config: AlgorithmConfig
) -> dict:
    runtime = db.get(RuntimeConfig, 1)
    active_ids = set()
    if runtime is not None:
        active_ids = {
            runtime.personal_algorithm_config_id,
            runtime.world_algorithm_config_id,
        }
    schema_label = "v" + str(config.schema_version)
    return {
        "id": str(config.id),
        "algorithm": config.algorithm,
        "schema_version": schema_label,
        "parameters": config.parameters or {},
        "config_hash": config.config_hash,
        "code_version": config.code_version,
        "created_at": config.created_at.isoformat(),
        "status": "active" if config.id in active_ids else (config.status or "draft"),
    }


@router.get("/admin/algorithm-configs")
def list_algorithm_configs(
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    configs = (
        db.execute(
            select(AlgorithmConfig)
            .where(AlgorithmConfig.id.is_not(None))
            .order_by(AlgorithmConfig.created_at)
        )
        .scalars()
        .all()
    )
    return [_serialize_algorithm_config(db, config) for config in configs]


@router.post("/admin/algorithm-configs", status_code=201)
def create_algorithm_config(
    body: AlgorithmConfigInput,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    if body.algorithm not in ("rule_based", "content_based", "hybrid"):
        raise ProblemError(
            422,
            "ALGORITHM_INVALID",
            "algorithm 只支持 rule_based/content_based/hybrid。",
        )
    digest_input = json.dumps(
        {"algorithm": body.algorithm, "parameters": body.parameters},
        sort_keys=True,
    )
    config = AlgorithmConfig(
        algorithm=body.algorithm,
        schema_version=1,
        parameters=body.parameters,
        config_hash=sha256_hex(digest_input),
        created_by=admin.id,
        status="ready",
    )
    db.add(config)
    db.flush()
    audit_event(
        db, admin, "algorithm_config.created", "algorithm_config", str(config.id),
        {"algorithm": body.algorithm}, request,
    )
    db.commit()
    return _serialize_algorithm_config(db, config)


def _serialize_feature_model(row: FeatureModel, active_id) -> dict:
    return {
        "id": str(row.id),
        "status": row.status,
        "document_count": row.document_count,
        "vocabulary_size": len(row.vocabulary or []),
        "feature_hash": row.feature_hash,
        "parameters": row.parameters or {},
        "created_at": row.created_at.isoformat(),
        "active": row.id == active_id,
    }


@router.get("/admin/feature-models")
def list_feature_models(
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    runtime = db.get(RuntimeConfig, 1)
    active_id = runtime.active_feature_model_id if runtime else None
    rows = db.execute(
        select(FeatureModel).order_by(FeatureModel.created_at.desc())
    ).scalars().all()
    return [_serialize_feature_model(row, active_id) for row in rows]


class FeatureModelInput(BaseModel):
    max_features: int = Field(default=20000, ge=1000, le=50000)
    activate: bool = False


@router.post("/admin/feature-models", status_code=201)
def create_feature_model(
    body: FeatureModelInput,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    try:
        row = build_feature_model(db, max_features=body.max_features)
    except ValueError as exc:
        raise ProblemError(
            409, "NO_ACTIVE_ARTICLES", "没有可用于构建特征的文章。"
        ) from exc
    if body.activate:
        runtime = db.get(RuntimeConfig, 1)
        if runtime is None:
            raise ProblemError(503, "RUNTIME_CONFIG_MISSING", "运行配置未初始化。")
        runtime.active_feature_model_id = row.id
        runtime.revision += 1
    audit_event(
        db,
        admin,
        "feature_model.created",
        "feature_model",
        str(row.id),
        {
            "document_count": row.document_count,
            "vocabulary_size": len(row.vocabulary or []),
            "activated": body.activate,
        },
        request,
    )
    db.commit()
    runtime = db.get(RuntimeConfig, 1)
    return _serialize_feature_model(
        row, runtime.active_feature_model_id if runtime else None
    )


def _serialize_runtime(db: DbSession, runtime: RuntimeConfig) -> dict:
    feature_model = (
        db.get(FeatureModel, runtime.active_feature_model_id)
        if runtime.active_feature_model_id
        else None
    )
    return {
        "recommendations_algorithm_id": str(runtime.personal_algorithm_config_id),
        "world_algorithm_id": str(runtime.world_algorithm_config_id),
        "feature_model_id": str(feature_model.id) if feature_model else None,
        "feature_model_version": feature_model.feature_hash[:12]
        if feature_model
        else "",
        "revision": runtime.revision,
        "etag": runtime_etag(runtime),
    }


@router.get("/admin/runtime-config")
def get_runtime_config(
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    runtime = db.get(RuntimeConfig, 1)
    if runtime is None:
        raise ProblemError(503, "RUNTIME_CONFIG_MISSING", "运行配置未初始化。")
    return _serialize_runtime(db, runtime)


class RuntimePatch(BaseModel):
    recommendations_algorithm_id: uuid.UUID | None = None
    world_algorithm_id: uuid.UUID | None = None
    feature_model_id: uuid.UUID | None = None


@router.patch("/admin/runtime-config")
def patch_runtime_config(
    body: RuntimePatch,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    runtime = db.get(RuntimeConfig, 1)
    if runtime is None:
        raise ProblemError(503, "RUNTIME_CONFIG_MISSING", "运行配置未初始化。")
    current_revision_from_if_match(
        request, runtime.revision, "runtime", str(runtime.id)
    )
    changes: dict = {}
    field_updates = (
        (
            "recommendations_algorithm_id",
            "personal_algorithm_config_id",
            body.recommendations_algorithm_id,
        ),
        (
            "world_algorithm_id",
            "world_algorithm_config_id",
            body.world_algorithm_id,
        ),
    )
    for api_field, model_field, value in field_updates:
        if value is not None:
            config = db.get(AlgorithmConfig, value)
            if config is None:
                raise ProblemError(
                    404, "ALGORITHM_CONFIG_NOT_FOUND", "算法配置不存在。"
                )
            setattr(runtime, model_field, value)
            changes[api_field] = str(value)
    if body.feature_model_id is not None:
        feature_model = db.get(FeatureModel, body.feature_model_id)
        if feature_model is None or feature_model.status != "ready":
            raise ProblemError(
                409,
                "FEATURE_MODEL_NOT_READY",
                "特征模型不存在或尚未就绪。",
            )
        runtime.active_feature_model_id = feature_model.id
        changes["active_feature_model_id"] = str(feature_model.id)
    runtime.revision += 1
    audit_event(
        db, admin, "runtime_config.updated", "runtime_config", "1", changes, request
    )
    db.commit()
    return _serialize_runtime(db, runtime)


class CurationInput(BaseModel):
    article_id: uuid.UUID
    priority: int = Field(ge=1, le=100)
    starts_at: datetime
    ends_at: datetime | None = None


def _serialize_curation(db: DbSession, curation: Curation) -> dict:
    article = db.get(Article, curation.article_id)
    version = (
        db.get(ArticleVersion, article.current_version_id)
        if article and article.current_version_id
        else None
    )
    now = datetime.now(UTC)
    if curation.withdrawn_at is not None:
        state = "withdrawn"
    elif curation.ends_at is not None and curation.ends_at <= now:
        state = "expired"
    else:
        state = "active"
    card = None
    if article is not None and version is not None:
        card = serialize_card(
            article,
            version,
            load_origins_by_article(db, [article.id]).get(article.id, []),
            load_media_by_version(db, [version.id]).get(version.id, []),
            dict(DEFAULT_VIEWER_STATE),
        )
    return {
        "id": str(curation.id),
        "article": card,
        "position": curation.priority,
        "valid_from": curation.starts_at.isoformat(),
        "valid_until": curation.ends_at.isoformat() if curation.ends_at else None,
        "state": state,
        "revision": curation.revision,
        "etag": curation_etag(curation),
    }


@router.get("/admin/curations")
def list_curations(
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    curations = (
        db.execute(
            select(Curation)
            .where(Curation.id.is_not(None))
            .order_by(Curation.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [_serialize_curation(db, item) for item in curations]


def _enqueue_world(db: DbSession) -> None:
    pending = db.scalar(
        select(func.count(Job.id)).where(
            Job.kind == "world_snapshot",
            Job.state.in_(("queued", "running", "retry_wait")),
        )
    )
    if not pending:
        db.add(Job(kind="world_snapshot", access_scope="system", payload={}))


@router.post("/admin/curations", status_code=201)
def create_curation(
    body: CurationInput,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    article = db.get(Article, body.article_id)
    if article is None or article.display_status != "active":
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在或不可精选。")
    curation = Curation(
        article_id=article.id,
        priority=body.priority,
        starts_at=body.starts_at,
        ends_at=body.ends_at,
        created_by=admin.id,
    )
    db.add(curation)
    audit_event(
        db, admin, "curation.created", "curation", "", {"priority": body.priority},
        request,
    )
    _enqueue_world(db)
    db.commit()
    return _serialize_curation(db, curation)


class CurationPatch(BaseModel):
    state: str | None = None
    priority: int | None = Field(default=None, ge=1, le=100)
    ends_at: datetime | None = None


@router.patch("/admin/curations/{curation_id}")
def patch_curation(
    curation_id: uuid.UUID,
    body: CurationPatch,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    curation = db.get(Curation, curation_id)
    if curation is None:
        raise ProblemError(404, "CURATION_NOT_FOUND", "精选不存在。")
    current_revision_from_if_match(
        request, curation.revision, "curation", str(curation.id)
    )
    if body.state == "withdrawn" and curation.withdrawn_at is None:
        curation.withdrawn_at = datetime.now(UTC)
    if body.priority is not None:
        curation.priority = body.priority
    if body.ends_at is not None:
        curation.ends_at = body.ends_at
    curation.revision += 1
    audit_event(
        db, admin, "curation.updated", "curation", str(curation.id),
        {"state": body.state or ""}, request,
    )
    _enqueue_world(db)
    db.commit()
    return _serialize_curation(db, curation)


@router.get("/admin/dataset-versions")
def list_dataset_versions(
    admin: User = Depends(require_admin),
):
    # MIND 数据集导入在实验阶段准备；当前没有真实导入的数据版本。
    return []


@router.post("/admin/datasets/{dataset_id}/import-jobs")
def import_dataset(
    dataset_id: uuid.UUID,
    admin: User = Depends(require_admin),
):
    raise ProblemError(
        501,
        "DATASET_IMPORT_NOT_IMPLEMENTED",
        "MIND 数据集导入尚未接入，将在实验阶段开放。",
    )


@router.get("/admin/experiment-runs")
def list_experiment_runs(
    admin: User = Depends(require_admin),
):
    return []


@router.post("/admin/experiment-runs")
def create_experiment_run(
    admin: User = Depends(require_admin),
):
    raise ProblemError(
        501,
        "EXPERIMENT_NOT_IMPLEMENTED",
        "实验运行依赖阶段5/7的实验管线，当前未开放。",
    )


@router.get("/admin/experiment-runs/{run_id}/metrics")
def experiment_metrics(
    run_id: uuid.UUID,
    admin: User = Depends(require_admin),
):
    raise ProblemError(404, "EXPERIMENT_RUN_NOT_FOUND", "实验运行不存在。")


@router.get("/admin/experiment-runs/{run_id}/cases")
def experiment_cases(
    run_id: uuid.UUID,
    admin: User = Depends(require_admin),
):
    raise ProblemError(404, "EXPERIMENT_RUN_NOT_FOUND", "实验运行不存在。")


@router.get("/admin/experiment-comparisons")
def experiment_comparison(
    run_ids: str = "",
    admin: User = Depends(require_admin),
):
    return {
        "run_ids": [],
        "comparable": False,
        "reason": "尚无真实实验运行结果可供比较。",
        "metrics": [],
    }
