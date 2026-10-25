"""采集链路：入库、去重、版本、出处合并、检索与撤下。"""

from __future__ import annotations

from pathlib import Path

from .conftest import write_headers

FIXTURES = Path(__file__).parent / "fixtures"
FEED_A_URL = "https://example-a.test/rss"
FEED_B_URL = "https://example-b.test/rss"


def unique_feed_url(base: str) -> str:
    """每个测试用独立订阅地址，避免跨测试的来源唯一约束冲突。"""
    import uuid

    return f"{base}/{uuid.uuid4().hex[:10]}"


def _patch_feed(monkeypatch, url: str, filename: str) -> None:
    raw = (FIXTURES / filename).read_bytes()

    def fake_fetch(target: str) -> bytes:
        if target == url:
            return raw
        raise RuntimeError(f"unexpected fetch: {target}")

    monkeypatch.setattr("app.ingest.fetch.fetch_feed", fake_fetch)


def create_source(admin_client, name: str, url: str) -> str:
    response = admin_client.post(
        "/api/v1/admin/sources",
        json={
            "name": name,
            "feed_url": url,
            "schedule": "",
            "rights_policy": "summary_allowed",
        },
        headers=write_headers(admin_client),
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def ingest(admin_client, source_id: str, key: str) -> None:
    import uuid

    unique_key = f"{key}-{uuid.uuid4().hex[:8]}"
    accepted = admin_client.post(
        f"/api/v1/admin/sources/{source_id}/ingest-jobs",
        json={},
        headers=write_headers(admin_client, unique_key),
    )
    assert accepted.status_code == 202, accepted.text
    drain_worker()


def drain_worker(rounds: int = 4) -> None:
    from app.jobs.worker import run_once

    for _ in range(rounds):
        if run_once() == 0:
            break


def batch_counts(admin_client) -> dict:
    batches = admin_client.get("/api/v1/admin/ingest-batches").json()
    assert batches, "应至少有一个采集批次"
    latest = batches[0]
    detail = admin_client.get(
        f"/api/v1/admin/ingest-batches/{latest['id']}"
    ).json()
    return detail["counts"]


def test_ingest_creates_articles_with_honest_counts(
    admin_client, reader_client, monkeypatch
):
    feed_url = unique_feed_url(FEED_A_URL)
    source_id = create_source(admin_client, "Example A Wire", feed_url)
    _patch_feed(monkeypatch, feed_url, "feed-a.xml")
    ingest(admin_client, source_id, "ingest-a-1")

    counts = batch_counts(admin_client)
    # 解析出 4 条：新建 2、重复 1、拒绝 1；主结论之和 = 4
    assert counts["created"] == 2
    assert counts["duplicate"] == 1
    assert counts["rejected"] == 1
    assert counts["parsed"] == 4
    # 无发布时间的条目按缺失口径统计（含被拒绝条目），不伪造发布时间
    assert counts["missing_published_at"] == 2

    listing = reader_client.get("/api/v1/articles").json()
    assert len(listing["items"]) == 2
    tidal = next(
        item
        for item in listing["items"]
        if item["title"] == "Tidal Station Reports Steady Output"
    )
    assert tidal["topic"]["code"] == "technology"
    assert tidal["content_kind"] == "image_article"
    assert tidal["cover"] is not None
    undated = next(
        item
        for item in listing["items"]
        if "Night Transit" in item["title"]
    )
    assert undated["published_at"] is None
    assert undated["date_quality"] == "missing"

    detail = reader_client.get(f"/api/v1/articles/{tidal['article_id']}").json()
    assert detail["content_versions"], "详情应包含摘要正文块"
    assert detail["original_links"][0]["url"].startswith("https://example-a.test")


def test_reingest_same_feed_is_unchanged(admin_client, monkeypatch):
    feed_url = unique_feed_url(FEED_A_URL)
    source_id = create_source(admin_client, "Example A Wire", feed_url)
    _patch_feed(monkeypatch, feed_url, "feed-a.xml")
    ingest(admin_client, source_id, "ingest-a-1")
    ingest(admin_client, source_id, "ingest-a-2")

    counts = batch_counts(admin_client)
    assert counts["created"] == 0
    assert counts["updated"] == 0
    assert counts["unchanged"] == 2
    # 重复采集不新增文章
    admin_articles = admin_client.get("/api/v1/admin/articles").json()
    assert len(admin_articles) == 2


def test_edited_entry_creates_new_version(admin_client, monkeypatch):
    feed_url = unique_feed_url(FEED_A_URL)
    source_id = create_source(admin_client, "Example A Wire", feed_url)
    _patch_feed(monkeypatch, feed_url, "feed-a.xml")
    ingest(admin_client, source_id, "ingest-a-1")

    _patch_feed(monkeypatch, feed_url, "feed-a-v2.xml")
    ingest(admin_client, source_id, "ingest-a-3")

    counts = batch_counts(admin_client)
    assert counts["updated"] == 1
    assert counts["unchanged"] == 1
    assert counts["created"] == 0

    articles = admin_client.get("/api/v1/admin/articles").json()
    tidal_admin = next(
        row for row in articles if "Tidal Station" in row["article"]["title"]
    )
    assert tidal_admin["article"]["title"] == (
        "Tidal Station Reports Record Output After Upgrade"
    )


def test_cross_source_same_url_merges_origin(admin_client, monkeypatch):
    feed_a_url = unique_feed_url(FEED_A_URL)
    source_a = create_source(admin_client, "Example A Wire", feed_a_url)
    _patch_feed(monkeypatch, feed_a_url, "feed-a.xml")
    ingest(admin_client, source_a, "ingest-a-1")

    feed_b_url = unique_feed_url(FEED_B_URL)
    source_b = create_source(admin_client, "Example B Review", feed_b_url)
    _patch_feed(monkeypatch, feed_b_url, "feed-b.xml")
    ingest(admin_client, source_b, "ingest-b-1")

    counts = batch_counts(admin_client)
    assert counts["created"] == 1
    assert counts["duplicate"] == 1
    assert counts["origins_added"] == 1

    articles = admin_client.get("/api/v1/admin/articles").json()
    assert len(articles) == 3
    tidal_admin = next(
        row for row in articles if "Tidal Station" in row["article"]["title"]
    )
    assert tidal_admin["origin_count"] == 2
    origins = admin_client.get(
        f"/api/v1/admin/articles/{tidal_admin['article']['article_id']}/origins"
    ).json()
    assert {origin["source_name"] for origin in origins} == {
        "Example A Wire",
        "Example B Review",
    }


def test_search_and_topic_filter(admin_client, reader_client, monkeypatch):
    feed_url = unique_feed_url(FEED_A_URL)
    source_id = create_source(admin_client, "Example A Wire", feed_url)
    _patch_feed(monkeypatch, feed_url, "feed-a.xml")
    ingest(admin_client, source_id, "ingest-a-1")

    search = reader_client.get(
        "/api/v1/articles", params={"q": "tidal", "sort": "relevance"}
    ).json()
    assert len(search["items"]) == 1
    assert "Tidal" in search["items"][0]["title"]

    topic = reader_client.get(
        "/api/v1/articles", params={"topic": "science"}
    ).json()
    assert len(topic["items"]) == 1
    assert "Night Transit" in topic["items"][0]["title"]


def test_withdrawn_article_hidden_from_public_list(admin_client, reader_client, monkeypatch):
    feed_url = unique_feed_url(FEED_A_URL)
    source_id = create_source(admin_client, "Example A Wire", feed_url)
    _patch_feed(monkeypatch, feed_url, "feed-a.xml")
    ingest(admin_client, source_id, "ingest-a-1")

    articles = admin_client.get("/api/v1/admin/articles").json()
    target = articles[0]
    etag = target["etag"]
    withdrawn = admin_client.patch(
        f"/api/v1/admin/articles/{target['article']['article_id']}/display-state",
        json={"display_state": "withdrawn", "reason": "测试撤下"},
        headers={**write_headers(admin_client), "if-match": etag},
    )
    assert withdrawn.status_code == 200
    assert withdrawn.json()["display_state"] == "withdrawn"

    listing = reader_client.get("/api/v1/articles").json()
    ids = [item["article_id"] for item in listing["items"]]
    assert target["article"]["article_id"] not in ids

    # 管理列表仍可见并标记撤下
    admin_articles = admin_client.get("/api/v1/admin/articles").json()
    row = next(
        item
        for item in admin_articles
        if item["article"]["article_id"] == target["article"]["article_id"]
    )
    assert row["display_state"] == "withdrawn"
    assert row["reason"] == "测试撤下"


def test_withdrawn_detail_closes_content_and_media(
    admin_client, reader_client, client, monkeypatch
):
    feed_url = unique_feed_url(FEED_A_URL)
    source_id = create_source(admin_client, "Example A Wire", feed_url)
    _patch_feed(monkeypatch, feed_url, "feed-a.xml")
    ingest(admin_client, source_id, "ingest-a-1")

    article = next(
        item
        for item in reader_client.get("/api/v1/articles").json()["items"]
        if item["cover"] is not None
    )
    article_id = article["article_id"]
    media_id = article["cover"]["media_id"]
    # 本人收藏后，撤下仍可看到最小元数据，但正文与图片关闭
    favorite = reader_client.put(
        f"/api/v1/me/articles/{article_id}/favorite",
        headers=write_headers(reader_client),
    )
    assert favorite.status_code == 200

    admin_article = next(
        row
        for row in admin_client.get("/api/v1/admin/articles").json()
        if row["article"]["article_id"] == article_id
    )
    withdrawn = admin_client.patch(
        f"/api/v1/admin/articles/{article_id}/display-state",
        json={"display_state": "withdrawn", "reason": "测试撤下"},
        headers={**write_headers(admin_client), "if-match": admin_article["etag"]},
    )
    assert withdrawn.status_code == 200

    detail = reader_client.get(f"/api/v1/articles/{article_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["availability"] == "withdrawn"
    assert body["content_versions"] == []
    assert body["cover"] is None
    assert body["withdrawn_reason"] == "测试撤下"

    media = reader_client.get(
        f"/api/v1/media/{media_id}", follow_redirects=False
    )
    assert media.status_code == 404

    # 无收藏/笔记/历史的读者不能凭链接读取撤下内容
    from .conftest import bootstrap_account, login

    bootstrap_account("unrelated-reader", "reader-password-1")
    login(client, "unrelated-reader", "reader-password-1")
    assert client.get(f"/api/v1/articles/{article_id}").status_code == 404


def test_ingest_retry_same_job_is_safe(admin_client, monkeypatch):
    from sqlalchemy import func, select

    from app.db import SessionLocal
    from app.ingest.service import run_ingest_job
    from app.models.ingest import IngestBatch, IngestItem
    from app.models.jobs import Job

    feed_url = unique_feed_url(FEED_A_URL)
    source_id = create_source(admin_client, "Example A Wire", feed_url)
    _patch_feed(monkeypatch, feed_url, "feed-a.xml")
    ingest(admin_client, source_id, "ingest-a-1")

    session = SessionLocal()
    try:
        job = session.execute(
            select(Job)
            .where(Job.kind == "source_ingest")
            .order_by(Job.created_at.desc())
        ).scalars().first()
        result = run_ingest_job(session, job)
        assert result["state"] == "succeeded"
        batch = session.execute(
            select(IngestBatch).where(IngestBatch.job_id == job.id)
        ).scalar_one()
        item_count = session.scalar(
            select(func.count(IngestItem.id)).where(
                IngestItem.batch_id == batch.id
            )
        )
        assert item_count == int(batch.counts.get("parsed", 0))
        assert item_count == 4
    finally:
        session.rollback()
        session.close()


def test_metadata_only_source_hides_summary_and_media(
    admin_client, reader_client, monkeypatch
):
    feed_url = unique_feed_url(FEED_A_URL)
    source = admin_client.post(
        "/api/v1/admin/sources",
        json={
            "name": "Metadata Only",
            "feed_url": feed_url,
            "schedule": "",
            "rights_policy": "metadata_only",
        },
        headers=write_headers(admin_client),
    ).json()
    _patch_feed(monkeypatch, feed_url, "feed-a.xml")
    ingest(admin_client, source["id"], "metadata-only")

    items = reader_client.get("/api/v1/articles").json()["items"]
    assert items
    assert all(item["summary"] is None for item in items)
    assert all(item["cover"] is None for item in items)
    detail = reader_client.get(f"/api/v1/articles/{items[0]['article_id']}").json()
    assert detail["content_versions"] == []
    assert detail["cover"] is None


def test_invalid_article_scheme_is_rejected(admin_client, monkeypatch):
    raw = (
        '<?xml version="1.0"?><rss version="2.0"><channel><title>Unsafe</title>'
        "<item><title>Unsafe link</title><guid>unsafe-1</guid>"
        "<link>javascript:alert(1)</link><description>bad</description></item>"
        "</channel></rss>"
    ).encode()
    feed_url = unique_feed_url("https://unsafe.test/rss")
    source_id = create_source(admin_client, "Unsafe", feed_url)

    def fake_fetch(target: str) -> bytes:
        assert target == feed_url
        return raw

    monkeypatch.setattr("app.ingest.fetch.fetch_feed", fake_fetch)
    ingest(admin_client, source_id, "unsafe-ingest")
    counts = batch_counts(admin_client)
    assert counts["rejected"] == 1
    assert counts["created"] == 0


def test_source_url_allows_query_string(admin_client):
    response = admin_client.post(
        "/api/v1/admin/sources",
        json={
            "name": "Query Feed",
            "feed_url": "https://query.test/rss?section=ai",
            "schedule": "",
            "rights_policy": "summary_allowed",
        },
        headers=write_headers(admin_client),
    )
    assert response.status_code == 201, response.text


def test_feed_fetch_rejects_private_network_target():
    from app.ingest.fetch import fetch_feed

    try:
        fetch_feed("http://127.0.0.1:5433/rss")
    except RuntimeError as exc:
        assert "forbidden_network_target" in str(exc)
    else:
        raise AssertionError("私网目标不应被允许抓取")


def test_reader_cannot_admin(reader_client):
    response = reader_client.get("/api/v1/admin/sources")
    assert response.status_code == 403
    assert response.json()["code"] == "ADMIN_REQUIRED"


def test_quality_report_counts(admin_client, monkeypatch):
    feed_url = unique_feed_url(FEED_A_URL)
    source_id = create_source(admin_client, "Example A Wire", feed_url)
    _patch_feed(monkeypatch, feed_url, "feed-a.xml")
    ingest(admin_client, source_id, "ingest-a-1")

    report = admin_client.get(
        "/api/v1/admin/data-quality", params={"scope": "global"}
    ).json()
    assert report["simulated"] is False
    assert report["before_count"] == 2
    assert report["missing_dates"] == 1
    tech = next(
        entry
        for entry in report["topic_distribution"]
        if entry["key"] == "technology"
    )
    assert tech["count"] == 1

    batches = admin_client.get("/api/v1/admin/ingest-batches").json()
    batch_report = admin_client.get(
        "/api/v1/admin/data-quality",
        params={"scope": "batch", "batch_id": batches[0]["id"]},
    ).json()
    assert batch_report["scope"] == "batch"
    assert batch_report["before_count"] == 4
