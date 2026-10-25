"""预设主题目录：中文标签 + 稳定编码，带版本号。"""

from __future__ import annotations

TOPIC_CATALOG_VERSION = "topics-v1"

# code -> 中文标签
TOPICS: dict[str, str] = {
    "world": "国际",
    "politics": "政治",
    "business": "财经",
    "technology": "科技",
    "science": "科学",
    "health": "健康",
    "environment": "环境",
    "culture": "文化",
    "sports": "体育",
    "education": "教育",
}

# 来源分类到目录编码的别名映射（小写比较）
_CATEGORY_ALIASES: dict[str, str] = {
    "world": "world",
    "international": "world",
    "global": "world",
    "world news": "world",
    "foreign": "world",
    "politics": "politics",
    "us politics": "politics",
    "uk politics": "politics",
    "business": "business",
    "business news": "business",
    "finance": "business",
    "financial": "business",
    "economy": "business",
    "economics": "business",
    "money": "business",
    "markets": "business",
    "china": "world",
    "asia": "world",
    "asia pacific": "world",
    "united states": "world",
    "americas": "world",
    "technology": "technology",
    "tech": "technology",
    "artificial intelligence": "technology",
    "machine learning": "technology",
    "ai": "technology",
    "science": "science",
    "science and technology": "science",
    "health": "health",
    "medicine": "health",
    "environment": "environment",
    "climate": "environment",
    "energy": "environment",
    "culture": "culture",
    "arts": "culture",
    "lifestyle": "culture",
    "travel": "culture",
    "sports": "sports",
    "sport": "sports",
    "football": "sports",
    "soccer": "sports",
    "education": "education",
}


def topic_catalog() -> list[dict[str, str]]:
    return [
        {"code": code, "label": label, "dictionary_version": TOPIC_CATALOG_VERSION}
        for code, label in TOPICS.items()
    ]


def map_category(raw: str | None) -> str | None:
    """把来源提供的分类映射到目录编码；无法识别时返回 None，不虚构主题。"""
    if not raw:
        return None
    key = raw.strip().lower()
    return _CATEGORY_ALIASES.get(key)
