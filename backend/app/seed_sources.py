"""可重复执行的来源清单：AI、经济、美国综合与中国报道。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models.catalog import Article, ArticleOrigin, ArticleVersion, Source

SOURCE_CATALOG: list[dict] = [
    {
        "name": "BBC World",
        "feed_url": "https://feeds.bbci.co.uk/news/world/rss.xml",
        "default_topic": "world",
        "schedule": "0 */2 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "BBC Politics",
        "feed_url": "https://feeds.bbci.co.uk/news/politics/rss.xml",
        "default_topic": "politics",
        "schedule": "0 */4 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "BBC Business",
        "feed_url": "https://feeds.bbci.co.uk/news/business/rss.xml",
        "default_topic": "business",
        "schedule": "0 */4 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "BBC China",
        "feed_url": "https://feeds.bbci.co.uk/news/world/asia/china/rss.xml",
        "default_topic": "world",
        "schedule": "0 */4 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "NPR Top Stories",
        "feed_url": "https://feeds.npr.org/1001/rss.xml",
        "default_topic": "world",
        "schedule": "0 */4 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "NPR World",
        "feed_url": "https://feeds.npr.org/1004/rss.xml",
        "default_topic": "world",
        "schedule": "0 */4 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "PBS NewsHour World",
        "feed_url": "https://www.pbs.org/newshour/feeds/rss/world",
        "default_topic": "world",
        "schedule": "0 */6 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "OpenAI News",
        "feed_url": "https://openai.com/news/rss.xml",
        "default_topic": "technology",
        "schedule": "0 */6 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "Anthropic News（第三方镜像）",
        "feed_url": "https://rsshub.bestblogs.dev/anthropic/news",
        "default_topic": "technology",
        "schedule": "0 */6 * * *",
        "rights": "summary_allowed",
        "mirror": "rsshub.bestblogs.dev",
    },
    {
        "name": "Google DeepMind",
        "feed_url": "https://deepmind.google/blog/rss.xml",
        "default_topic": "technology",
        "schedule": "0 */6 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "Google AI Blog",
        "feed_url": "https://blog.google/technology/ai/rss/",
        "default_topic": "technology",
        "schedule": "0 */6 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "Microsoft Research",
        "feed_url": "https://www.microsoft.com/en-us/research/feed/",
        "default_topic": "technology",
        "schedule": "0 */6 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "TechCrunch AI",
        "feed_url": "https://techcrunch.com/category/artificial-intelligence/feed/",
        "default_topic": "technology",
        "schedule": "0 */6 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "The Verge AI",
        "feed_url": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
        "default_topic": "technology",
        "schedule": "0 */6 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "MIT Technology Review",
        "feed_url": "https://www.technologyreview.com/feed/",
        "default_topic": "technology",
        "schedule": "0 */6 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "CNBC Economy",
        "feed_url": "https://www.cnbc.com/id/20910258/device/rss/rss.html",
        "default_topic": "business",
        "schedule": "0 */4 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "The Economist Finance & Economics",
        "feed_url": "https://www.economist.com/finance-and-economics/rss.xml",
        "default_topic": "business",
        "schedule": "0 */6 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "SCMP China",
        "feed_url": "https://www.scmp.com/rss/4/feed",
        "default_topic": "world",
        "schedule": "0 */4 * * *",
        "rights": "summary_allowed",
    },
    {
        "name": "CGTN China",
        "feed_url": "https://www.cgtn.com/subscribe/rss/section/china.xml",
        "default_topic": "world",
        "schedule": "0 */4 * * *",
        "rights": "summary_allowed",
    },
]


def seed_sources(db: Session) -> tuple[int, int]:
    created = 0
    updated = 0
    for item in SOURCE_CATALOG:
        source = db.execute(
            select(Source).where(Source.feed_url == item["feed_url"])
        ).scalar_one_or_none()
        if source is None:
            db.add(
                Source(
                    name=item["name"],
                    feed_url=item["feed_url"],
                    default_topic=item["default_topic"],
                    enabled=True,
                    schedule={"expression": item["schedule"]},
                    policy={
                        "rights": item["rights"],
                        "translation": True,
                        **({"mirror": item["mirror"]} if item.get("mirror") else {}),
                    },
                )
            )
            created += 1
            continue
        changed = False
        if source.name != item["name"]:
            source.name = item["name"]
            changed = True
        if source.default_topic != item["default_topic"]:
            source.default_topic = item["default_topic"]
            changed = True
        schedule = (source.schedule or {}).get("expression", "")
        if schedule != item["schedule"]:
            source.schedule = {"expression": item["schedule"]}
            changed = True
        if (
            (source.policy or {}).get("rights") != item["rights"]
            or not (source.policy or {}).get("translation")
            or (
                item.get("mirror")
                and (source.policy or {}).get("mirror") != item["mirror"]
            )
        ):
            source.policy = {
                "rights": item["rights"],
                "translation": True,
                **({"mirror": item["mirror"]} if item.get("mirror") else {}),
            }
            source.policy_revision += 1
            changed = True
        if changed:
            source.revision += 1
            updated += 1
    db.flush()
    # 旧文章在默认主题上线前入库，按来源补齐当前版本的分类，避免永久“综合”。
    for item in SOURCE_CATALOG:
        source = db.execute(
            select(Source).where(Source.feed_url == item["feed_url"])
        ).scalar_one()
        if source.default_topic is None:
            continue
        versions = db.execute(
            select(ArticleVersion)
            .join(Article, Article.current_version_id == ArticleVersion.id)
            .join(ArticleOrigin, ArticleOrigin.article_id == Article.id)
            .where(
                ArticleOrigin.source_id == source.id,
                ArticleVersion.category_code.is_(None),
            )
        ).scalars().all()
        for version in versions:
            version.category_code = source.default_topic
    db.commit()
    return created, updated
