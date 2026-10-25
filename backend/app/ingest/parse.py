"""RSS/Atom 订阅解析（feedparser），输出规范化条目。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from time import struct_time
from urllib.parse import urljoin

import feedparser

from ..config import get_settings
from .normalize import safe_web_url, strip_html

PARSER_VERSION = "feedparser-6"


@dataclass
class ParsedMedia:
    kind: str  # cover / video_link
    url: str
    mime_type: str = ""
    alt_text: str = ""


@dataclass
class ParsedEntry:
    external_key: str
    title: str
    url: str
    normalized_url: str
    summary_html: str | None
    author: str | None
    published_at: datetime | None
    date_quality: str  # valid / missing / invalid
    category: str | None
    media: list[ParsedMedia] = field(default_factory=list)
    quality_flags: dict = field(default_factory=dict)


@dataclass
class ParsedFeed:
    title: str
    entries: list[ParsedEntry]


def _struct_to_utc(parsed: struct_time | None) -> datetime | None:
    if parsed is None:
        return None
    try:
        return datetime(
            parsed.tm_year, parsed.tm_mon, parsed.tm_mday,
            parsed.tm_hour, parsed.tm_min, parsed.tm_sec, tzinfo=UTC,
        )
    except (ValueError, TypeError):
        return None


def _media_url(raw: str, base_url: str) -> str | None:
    if not raw:
        return None
    return safe_web_url(urljoin(base_url, raw))


def _extract_media(entry, base_url: str) -> list[ParsedMedia]:
    media: list[ParsedMedia] = []
    for enclosure in getattr(entry, "enclosures", []) or []:
        href = _media_url(enclosure.get("href") or "", base_url)
        mime = (enclosure.get("type") or "").lower()
        if not href:
            continue
        if mime.startswith("image/"):
            media.append(ParsedMedia(kind="cover", url=href, mime_type=mime))
        elif mime.startswith("video/"):
            media.append(ParsedMedia(kind="video_link", url=href, mime_type=mime))
    for thumbnail in getattr(entry, "media_thumbnail", []) or []:
        url = _media_url(thumbnail.get("url") or "", base_url)
        if url and not any(item.url == url for item in media):
            media.append(
                ParsedMedia(kind="cover", url=url, mime_type="image/*")
            )
    for content in getattr(entry, "media_content", []) or []:
        url = _media_url(content.get("url") or "", base_url)
        mime = (content.get("type") or "").lower()
        if not url:
            continue
        if mime.startswith("image/") and not any(
            item.url == url for item in media
        ):
            media.append(ParsedMedia(kind="cover", url=url, mime_type=mime))
    return media


def parse_feed(raw: bytes, base_url: str = "") -> ParsedFeed:
    parsed = feedparser.parse(raw)
    if parsed.bozo and not parsed.entries:
        raise ValueError(f"feed_parse_failed: {parsed.bozo_exception}")
    settings = get_settings()
    entries: list[ParsedEntry] = []
    for entry in parsed.entries[: settings.ingest_max_entries]:
        raw_link = entry.get("link") or ""
        link = urljoin(base_url, raw_link) if raw_link else ""
        normalized_url = safe_web_url(link) if link else None
        title_html = entry.get("title") or ""
        title = strip_html(title_html).strip()
        guid = (entry.get("id") or "").strip()
        summary_html = entry.get("summary") or None
        author = strip_html(entry.get("author") or "").strip() or None
        published = _struct_to_utc(
            entry.get("published_parsed") or entry.get("updated_parsed")
        )
        if published is not None:
            # 异常时间（明显早于RSS普及或晚于当前）按 invalid 处理，不冒充真实发布时间
            now = datetime.now(UTC)
            if published.year < 1995 or published > now:
                date_quality = "invalid"
                published = None
            else:
                date_quality = "valid"
        else:
            date_quality = "missing"

        category = None
        for tag in entry.get("tags") or []:
            candidate = (tag.get("term") or tag.get("label") or "").strip()
            if candidate:
                category = candidate
                break

        flags: dict = {}
        if raw_link and not normalized_url:
            flags["url"] = "invalid"
        if date_quality != "valid":
            flags["date"] = date_quality
        if not summary_html:
            flags["summary"] = "missing"
        elif len(strip_html(summary_html)) > settings.summary_max_chars:
            flags["summary"] = "truncated"
        if not author:
            flags["author"] = "missing"

        external_key = guid or (normalized_url or "")
        entries.append(
            ParsedEntry(
                external_key=external_key,
                title=title,
                url=link if normalized_url else "",
                normalized_url=normalized_url or "",
                summary_html=summary_html,
                author=author,
                published_at=published,
                date_quality=date_quality,
                category=category,
                media=_extract_media(entry, base_url)[:3],
                quality_flags=flags,
            )
        )
    return ParsedFeed(title=parsed.feed.get("title") or base_url, entries=entries)
