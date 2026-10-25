"""标题+摘要机器翻译：存储、标记与 API 输出。"""

from __future__ import annotations

from sqlalchemy import select

from .test_ingest import FEED_A_URL, create_source, ingest, unique_feed_url


def test_translation_is_machine_labeled_and_exposed(
    admin_client, reader_client, monkeypatch
):
    from app.db import SessionLocal
    from app.models.catalog import Article, ArticleVersion
    from app.models.jobs import Job

    feed_url = unique_feed_url(FEED_A_URL)
    source_id = create_source(admin_client, "Example A Wire", feed_url)

    from pathlib import Path

    raw = (Path(__file__).parent / "fixtures" / "feed-a.xml").read_bytes()

    def fake_fetch(target: str) -> bytes:
        assert target == feed_url
        return raw

    monkeypatch.setattr("app.ingest.fetch.fetch_feed", fake_fetch)
    ingest(admin_client, source_id, "translate-ingest")

    session = SessionLocal()
    try:
        article, version = session.execute(
            select(Article, ArticleVersion)
            .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
            .where(ArticleVersion.title.like("Tidal%"))
        ).one()
        job = Job(
            kind="translate_version",
            access_scope="system",
            payload={"version_id": str(version.id)},
        )
        session.add(job)
        session.commit()

        from app.translate.config import EffectiveTranslationConfig

        monkeypatch.setattr(
            "app.translate.service.load_translation_config",
            lambda db: EffectiveTranslationConfig(
                base_url="https://translate.test/v1",
                model="test-model",
                api_key="test-key",
                provider="openai-compatible",
            ),
        )
        monkeypatch.setattr(
            "app.translate.service._call_provider",
            lambda config, title, summary: (
                "潮汐站报告稳定输出",
                "虚构的潮汐设施测试译文。",
            ),
        )
        from app.translate.service import translate_version

        result = translate_version(session, job)
        assert result["state"] == "succeeded"
        session.refresh(version)
        assert version.translation_status == "ready"
        assert version.title_zh == "潮汐站报告稳定输出"
        article_id = article.id
    finally:
        session.close()

    detail = reader_client.get(f"/api/v1/articles/{article_id}")
    assert detail.status_code == 200
    translation = detail.json()["translation"]
    assert translation["machine_generated"] is True
    assert translation["title"] == "潮汐站报告稳定输出"
    assert translation["status"] == "ready"


def test_translation_without_provider_does_not_call_or_fake(
    admin_client, monkeypatch
):
    from app.db import SessionLocal
    from app.models.catalog import Article, ArticleVersion
    from app.models.jobs import Job

    feed_url = unique_feed_url(FEED_A_URL)
    source_id = create_source(admin_client, "Example A Wire", feed_url)
    from pathlib import Path

    raw = (Path(__file__).parent / "fixtures" / "feed-a.xml").read_bytes()
    monkeypatch.setattr(
        "app.ingest.fetch.fetch_feed", lambda target: raw
    )
    ingest(admin_client, source_id, "translate-off")

    session = SessionLocal()
    try:
        _, version = session.execute(
            select(Article, ArticleVersion)
            .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
            .where(ArticleVersion.title.like("Tidal%"))
        ).one()
        job = Job(
            kind="translate_version",
            access_scope="system",
            payload={"version_id": str(version.id)},
        )
        session.add(job)
        session.commit()
        monkeypatch.setattr(
            "app.translate.service.load_translation_config", lambda db: None
        )
        from app.translate.service import translate_version

        result = translate_version(session, job)
        assert result["state"] == "failed"
        assert result["error_code"] == "TRANSLATION_NOT_CONFIGURED"
        assert version.translation_status != "ready"
    finally:
        session.close()
