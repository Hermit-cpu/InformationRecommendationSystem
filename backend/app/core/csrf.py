"""写请求的来源（Origin）与防伪（CSRF）校验。"""

from __future__ import annotations

import hmac
from urllib.parse import urlsplit

from fastapi import Request
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models.account import SessionRow
from .security import token_hash
from ..api.problems import ProblemError

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _same_origin(request: Request, origin: str) -> bool:
    parsed = urlsplit(origin)
    host = request.headers.get("host", "")
    forwarded_host = request.headers.get("x-forwarded-host")
    if forwarded_host:
        host = forwarded_host
    forwarded_proto = request.headers.get("x-forwarded-proto")
    scheme = forwarded_proto or request.url.scheme
    return parsed.scheme == scheme and parsed.netloc == host


def verify_origin(request: Request) -> None:
    if request.method in SAFE_METHODS:
        return
    origin = request.headers.get("origin")
    if origin is None:
        raise ProblemError(403, "ORIGIN_REQUIRED", "写请求缺少 Origin 头。")
    settings = get_settings()
    if _same_origin(request, origin) or origin.rstrip("/") in [
        allowed.rstrip("/") for allowed in settings.additional_allowed_origins
    ]:
        return
    raise ProblemError(403, "ORIGIN_NOT_ALLOWED", "请求来源不被允许。")


def verify_csrf(request: Request, session: SessionRow | None) -> None:
    if request.method in SAFE_METHODS:
        return
    token = request.headers.get("x-csrf-token")
    if (
        session is None
        or not token
        or not hmac.compare_digest(token_hash(token), session.csrf_hash)
    ):
        raise ProblemError(
            403, "CSRF_INVALID", "防伪令牌无效，请刷新页面后重试。"
        )
