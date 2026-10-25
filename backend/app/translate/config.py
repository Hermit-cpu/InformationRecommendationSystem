"""解析管理端或环境变量中的翻译配置。"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from ..config import get_settings
from ..core.crypto import decrypt_secret
from ..models.ai import TranslationConfig


@dataclass(frozen=True)
class EffectiveTranslationConfig:
    base_url: str
    model: str
    api_key: str
    provider: str


def load_translation_config(db: Session) -> EffectiveTranslationConfig | None:
    row = db.get(TranslationConfig, 1)
    if row is not None:
        if not row.enabled:
            return None
        api_key = decrypt_secret(row.secret_ciphertext)
        if not row.base_url or not row.model or not api_key:
            return None
        return EffectiveTranslationConfig(
            base_url=row.base_url,
            model=row.model,
            api_key=api_key,
            provider="openai-compatible",
        )
    settings = get_settings()
    if (
        settings.translation_base_url
        and settings.translation_model
        and settings.translation_api_key
    ):
        return EffectiveTranslationConfig(
            base_url=settings.translation_base_url,
            model=settings.translation_model,
            api_key=settings.translation_api_key,
            provider="openai-compatible",
        )
    return None
