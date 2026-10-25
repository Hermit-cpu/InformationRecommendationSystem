"""版本化特征模型构建与读取。"""

from __future__ import annotations

import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.catalog import Article, ArticleVersion
from ..models.feed import FeatureModel, RuntimeConfig
from .text import PREPROCESSOR_VERSION, TfidfModel, article_text, fit_tfidf, model_from_payload

DEFAULT_MAX_FEATURES = 20000


def build_feature_model(db: Session, max_features: int = DEFAULT_MAX_FEATURES) -> FeatureModel:
    rows = db.execute(
        select(Article, ArticleVersion)
        .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
        .where(Article.display_status == "active")
        .order_by(Article.id)
    ).all()
    documents = [article_text(version.title, version.summary) for _, version in rows]
    if not documents:
        raise ValueError("no active articles")
    model = fit_tfidf(documents, max_features=max_features)
    payload = {"vocabulary": model.vocabulary, "idf": model.idf}
    digest = hashlib.sha256(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ).hexdigest()
    row = FeatureModel(
        preprocessor_version=PREPROCESSOR_VERSION,
        feature_hash=digest,
        vocabulary=model.vocabulary,
        idf=model.idf,
        parameters={
            "max_features": max_features,
            "min_df": 2,
            "vectorizer": "tfidf-en-v1",
            "document_count": len(documents),
        },
        document_count=len(documents),
        status="ready",
    )
    db.add(row)
    db.commit()
    return row


def feature_model_from_row(row: FeatureModel) -> TfidfModel:
    return model_from_payload(row.vocabulary or [], row.idf or [])


def active_feature_model(db: Session) -> FeatureModel | None:
    runtime = db.get(RuntimeConfig, 1)
    if runtime is None or runtime.active_feature_model_id is None:
        return None
    row = db.get(FeatureModel, runtime.active_feature_model_id)
    if row is None or row.status != "ready":
        return None
    return row
