"""签名不透明游标，用于稳定翻页。"""

from __future__ import annotations

import base64
import json
from typing import Any

from ..config import get_settings
from ..core.security import hmac_sha256
from .problems import ProblemError


def encode_cursor(payload: dict[str, Any]) -> str:
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    encoded = base64.urlsafe_b64encode(body.encode("utf-8")).decode("ascii")
    sig = base64.urlsafe_b64encode(
        hmac_sha256(get_settings().cursor_secret, encoded).digest()
    ).decode("ascii").rstrip("=")
    return f"{encoded}.{sig}"


def decode_cursor(cursor: str) -> dict[str, Any]:
    encoded, _, sig = cursor.rpartition(".")
    if not encoded or not sig:
        raise ProblemError(400, "CURSOR_INVALID", "翻页游标格式无效。")
    expected = base64.urlsafe_b64encode(
        hmac_sha256(get_settings().cursor_secret, encoded).digest()
    ).decode("ascii").rstrip("=")
    if sig != expected:
        raise ProblemError(400, "CURSOR_INVALID", "翻页游标签名无效。")
    try:
        payload = json.loads(
            base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        )
    except Exception:
        raise ProblemError(400, "CURSOR_INVALID", "翻页游标无法解析。") from None
    if not isinstance(payload, dict):
        raise ProblemError(400, "CURSOR_INVALID", "翻页游标无法解析。")
    return payload
