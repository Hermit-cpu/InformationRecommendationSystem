"""管理端密钥的对称加密。未单独配置主密钥时从会话密钥派生。"""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet

from ..config import get_settings


def _fernet() -> Fernet:
    settings = get_settings()
    material = settings.data_encryption_key or settings.session_secret
    key = base64.urlsafe_b64encode(
        hashlib.sha256(material.encode("utf-8")).digest()
    )
    return Fernet(key)


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(value: str | None) -> str | None:
    if not value:
        return None
    return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
