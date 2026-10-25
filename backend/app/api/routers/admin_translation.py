"""管理端：标题+摘要机器翻译配置。密钥只写不读。"""

from __future__ import annotations

from fastapi import Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DbSession

from ...core.crypto import encrypt_secret
from ...db import get_db
from ...ingest.fetch import _ensure_public_target, _validate_url
from ...models.account import User
from ...models.ai import TranslationConfig
from ..deps import require_admin
from ..etag import (
    current_revision_from_if_match,
    require_create_precondition,
    revision_etag,
)
from ..problems import ProblemError
from .admin_common import admin_router, audit_event

router = admin_router()


class TranslationConfigInput(BaseModel):
    enabled: bool
    base_url: str = Field(default="", max_length=2048)
    model: str = Field(default="", max_length=256)
    api_key: str | None = Field(default=None, max_length=2048)


def _etag(row: TranslationConfig | None) -> str:
    return revision_etag(
        "translation_config", "1", row.revision if row else 0
    )


def _serialize(row: TranslationConfig | None) -> dict:
    return {
        "enabled": bool(row and row.enabled),
        "base_url": row.base_url if row else "",
        "model": row.model if row else "",
        "has_key": bool(row and row.secret_ciphertext),
        "key_hint": row.secret_hint if row else None,
        "revision": row.revision if row else 0,
        "etag": _etag(row),
        "updated_at": row.updated_at.isoformat()
        if row and row.updated_at
        else None,
    }


@router.get("/admin/translation-config")
def get_translation_config(
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    return _serialize(db.get(TranslationConfig, 1))


@router.put("/admin/translation-config")
def save_translation_config(
    body: TranslationConfigInput,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    row = db.get(TranslationConfig, 1)
    if row is None:
        require_create_precondition(request)
    else:
        current_revision_from_if_match(
            request, row.revision, "translation_config", "1"
        )

    base_url = body.base_url.strip().rstrip("/")
    model = body.model.strip()
    if body.enabled:
        if not base_url or not model:
            raise ProblemError(
                422, "TRANSLATION_CONFIG_INCOMPLETE", "启用翻译需要服务地址和模型。"
            )
        _validate_url(base_url)
        _ensure_public_target(base_url)
        if body.api_key is None and (row is None or not row.secret_ciphertext):
            raise ProblemError(
                422, "TRANSLATION_KEY_REQUIRED", "首次启用翻译需要提供密钥。"
            )

    if (
        row is not None
        and row.base_url
        and base_url != row.base_url
        and body.api_key is None
    ):
        raise ProblemError(
            422,
            "TRANSLATION_KEY_REQUIRED",
            "更换服务地址时必须重新提供密钥。",
        )

    if body.api_key is not None:
        key = body.api_key.strip()
        if not key or any(ch in key for ch in "\r\n"):
            raise ProblemError(
                422, "TRANSLATION_KEY_INVALID", "密钥不能为空或包含换行。"
            )
        ciphertext = encrypt_secret(key)
        hint = f"…{key[-4:]}" if len(key) >= 4 else "已配置"

    if row is None:
        row = TranslationConfig(
            id=1,
            enabled=body.enabled,
            base_url=base_url,
            model=model,
            secret_ciphertext=ciphertext if body.api_key is not None else None,
            secret_hint=hint if body.api_key is not None else None,
            revision=1,
            updated_by=admin.id,
        )
        db.add(row)
    else:
        row.enabled = body.enabled
        row.base_url = base_url
        row.model = model
        if body.api_key is not None:
            row.secret_ciphertext = ciphertext
            row.secret_hint = hint
        row.revision += 1
        row.updated_by = admin.id
    audit_event(
        db,
        admin,
        "translation_config.updated",
        "translation_config",
        "1",
        {
            "enabled": body.enabled,
            "base_url": base_url,
            "model": model,
            "key_replaced": body.api_key is not None,
        },
        request,
    )
    db.commit()
    return _serialize(row)
