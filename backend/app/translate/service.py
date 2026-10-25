"""标题与摘要的中文机器翻译。

只做标题+摘要；翻译结果明确标记为机器生成。提供商未配置时不发起请求，
页面保持英文。中文结果不进入英文全文检索。
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime

import httpx
from sqlalchemy.orm import Session as DbSession

from ..config import get_settings
from ..ingest.fetch import _ensure_public_target, _validate_url
from ..models.catalog import ArticleVersion
from ..models.jobs import Job
from .config import EffectiveTranslationConfig, load_translation_config

logger = logging.getLogger("infosys.translate")


def configured(db: DbSession) -> bool:
    return load_translation_config(db) is not None


def _call_provider(
    config: EffectiveTranslationConfig,
    title: str,
    summary: str | None,
) -> tuple[str, str | None]:
    settings = get_settings()
    base = config.base_url.rstrip("/")
    _validate_url(base)
    _ensure_public_target(base)
    response = httpx.post(
        f"{base}/chat/completions",
        headers={
            "authorization": f"Bearer {config.api_key}",
            "content-type": "application/json",
        },
        json={
            "model": config.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You translate English news metadata into Simplified Chinese. "
                        "Return strict JSON with keys title_zh and summary_zh. "
                        "Do not add facts, opinions, or commentary. "
                        "If summary is empty, summary_zh must be null."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {"title": title, "summary": summary or ""},
                        ensure_ascii=False,
                    ),
                },
            ],
        },
        timeout=settings.translation_timeout_seconds,
    )
    response.raise_for_status()
    content = response.json()["choices"][0]["message"]["content"]
    payload = json.loads(content)
    title_zh = str(payload.get("title_zh") or "").strip()
    summary_raw = payload.get("summary_zh")
    summary_zh = str(summary_raw).strip() if summary_raw else None
    if not title_zh:
        raise ValueError("empty_translation")
    return title_zh, summary_zh


def translate_version(db: DbSession, job: Job) -> dict:
    version_id = uuid.UUID(str((job.payload or {}).get("version_id", "")))
    version = db.get(ArticleVersion, version_id)
    if version is None:
        return {
            "state": "failed",
            "error_code": "VERSION_NOT_FOUND",
            "sanitized_detail": {"reason": "文章版本不存在"},
        }
    if version.translation_status == "ready":
        return {"state": "succeeded", "result_ref": {"version_id": str(version.id)}}
    config = load_translation_config(db)
    if config is None:
        return {
            "state": "failed",
            "error_code": "TRANSLATION_NOT_CONFIGURED",
            "sanitized_detail": {"reason": "未配置翻译服务"},
        }
    try:
        title_zh, summary_zh = _call_provider(
            config, version.title, version.summary
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("translation failed for %s: %s", version.id, type(exc).__name__)
        version.translation_status = "failed"
        version.translation_error = type(exc).__name__[:64]
        db.commit()
        return {
            "state": "retry",
            "error_code": "TRANSLATION_FAILED",
            "sanitized_detail": {"reason": type(exc).__name__},
        }
    version.title_zh = title_zh
    version.summary_zh = summary_zh
    version.translation_status = "ready"
    version.translation_provider = config.provider
    version.translation_model = config.model
    version.translation_error = None
    version.translated_at = datetime.now(UTC)
    db.commit()
    return {"state": "succeeded", "result_ref": {"version_id": str(version.id)}}
