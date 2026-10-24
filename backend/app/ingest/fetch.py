"""订阅抓取：超时与大小预算受控，仅允许 http/https。"""

from __future__ import annotations

import httpx

from ..api.problems import ProblemError
from ..config import get_settings


def _validate_url(url: str) -> None:
    from urllib.parse import urlsplit

    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise ProblemError(422, "SOURCE_URL_INVALID", "来源地址必须是 http/https。")
    if parts.username or parts.password:
        raise ProblemError(
            422, "SOURCE_URL_INVALID", "来源地址不允许携带账号密码。"
        )
    if not parts.netloc:
        raise ProblemError(422, "SOURCE_URL_INVALID", "来源地址缺少主机名。")


def fetch_feed(url: str) -> bytes:
    """抓取订阅内容。限制重定向次数与响应体积，超预算即失败。"""
    _validate_url(url)
    settings = get_settings()
    seen_redirects = 0
    current = url
    while True:
        with httpx.Client(
            timeout=settings.fetch_timeout_seconds,
            follow_redirects=False,
            headers={"user-agent": "infosys-ingest/0.1"},
        ) as client:
            response = client.get(current)
        if response.status_code in (301, 302, 303, 307, 308):
            location = response.headers.get("location", "")
            if not location:
                raise RuntimeError("redirect_without_location")
            current = str(response.next_request.url) if response.next_request else location
            seen_redirects += 1
            if seen_redirects > 3:
                raise RuntimeError("too_many_redirects")
            continue
        response.raise_for_status()
        if len(response.content) > settings.fetch_max_bytes:
            raise RuntimeError("feed_too_large")
        return response.content
