"""URL 规范化与文本清洗（版本 v1）。"""

from __future__ import annotations

import hashlib
import re
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

NORMALIZER_VERSION = "v1"

_TRACKING_PREFIXES = ("utm_", "fbclid", "gclid", "ref", "source")


def normalize_url(raw_url: str) -> str:
    parts = urlsplit(raw_url.strip())
    scheme = parts.scheme.lower()
    host = parts.netloc.lower()
    path = parts.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    query_pairs = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not any(key.lower().startswith(prefix) for prefix in _TRACKING_PREFIXES)
    ]
    query_pairs.sort()
    return urlunsplit((scheme, host, path, urlencode(query_pairs), ""))


def safe_web_url(raw_url: str | None) -> str | None:
    """只接受 http/https 且带主机名的外部地址，拒绝脚本、数据和凭据。"""
    if not raw_url:
        return None
    try:
        parts = urlsplit(raw_url.strip())
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https"):
        return None
    if not parts.netloc or parts.username or parts.password:
        return None
    return normalize_url(raw_url)


def url_hash(normalized: str) -> str:
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class _TextExtractor(HTMLParser):
    _SKIP = {"script", "style"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip_depth += 1

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data):
        if self._skip_depth == 0 and data.strip():
            self._chunks.append(data.strip())

    @property
    def text(self) -> str:
        return " ".join(self._chunks)


def strip_html(html: str | None) -> str:
    if not html:
        return ""
    extractor = _TextExtractor()
    try:
        extractor.feed(html)
        extractor.close()
    except Exception:
        return re.sub(r"<[^>]+>", " ", html).strip()
    return extractor.text


def truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def metadata_hash(
    *, title: str, summary: str | None, author: str | None,
    published_iso: str | None, category: str | None,
) -> str:
    parts = [
        title.strip(),
        (summary or "").strip(),
        (author or "").strip(),
        published_iso or "",
        (category or "").strip().lower(),
    ]
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()
