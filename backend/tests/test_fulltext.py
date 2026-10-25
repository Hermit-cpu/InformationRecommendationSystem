"""许可来源全文抓取：只对 full_text_allowed 生效。"""

from __future__ import annotations

from pathlib import Path

from .conftest import write_headers
from .test_ingest import FEED_A_URL, drain_worker, unique_feed_url


def test_full_text_is_stored_only_for_licensed_source(
    admin_client, reader_client, monkeypatch
):
    feed_url = unique_feed_url(FEED_A_URL)
    source = admin_client.post(
        "/api/v1/admin/sources",
        json={
            "name": "Licensed Full Text",
            "feed_url": feed_url,
            "default_topic": "technology",
            "schedule": "",
            "rights_policy": "full_text_allowed",
        },
        headers=write_headers(admin_client),
    ).json()
    raw = (Path(__file__).parent / "fixtures" / "feed-a.xml").read_bytes()

    def fake_feed(target: str) -> bytes:
        assert target == feed_url
        return raw

    monkeypatch.setattr("app.ingest.fetch.fetch_feed", fake_feed)
    monkeypatch.setattr(
        "app.ingest.fulltext.fetch_article_html",
        lambda url: "<html><article>First paragraph.\nSecond paragraph.</article></html>",
    )
    monkeypatch.setattr(
        "app.ingest.fulltext.extract_text",
        lambda html: "First paragraph.\nSecond paragraph.",
    )

    accepted = admin_client.post(
        f"/api/v1/admin/sources/{source['id']}/ingest-jobs",
        json={},
        headers=write_headers(admin_client, "fulltext-ingest"),
    )
    assert accepted.status_code == 202
    drain_worker(rounds=8)

    items = reader_client.get("/api/v1/articles").json()["items"]
    tidal = next(item for item in items if item["title"].startswith("Tidal"))
    detail = reader_client.get(f"/api/v1/articles/{tidal['article_id']}").json()
    full = [
        content
        for content in detail["content_versions"]
        if content["scope"] == "full"
    ]
    assert full, "许可来源应存入全文正文块"
    assert full[0]["blocks"][0]["text"] == "First paragraph."


def test_summary_source_never_gets_full_text(
    admin_client, reader_client, monkeypatch
):
    feed_url = unique_feed_url(FEED_A_URL)
    source = admin_client.post(
        "/api/v1/admin/sources",
        json={
            "name": "Summary Only",
            "feed_url": feed_url,
            "schedule": "",
            "rights_policy": "summary_allowed",
        },
        headers=write_headers(admin_client),
    ).json()
    raw = (Path(__file__).parent / "fixtures" / "feed-a.xml").read_bytes()
    monkeypatch.setattr("app.ingest.fetch.fetch_feed", lambda target: raw)
    accepted = admin_client.post(
        f"/api/v1/admin/sources/{source['id']}/ingest-jobs",
        json={},
        headers=write_headers(admin_client, "summary-only"),
    )
    assert accepted.status_code == 202
    drain_worker(rounds=8)

    items = reader_client.get("/api/v1/articles").json()["items"]
    tidal = next(item for item in items if item["title"].startswith("Tidal"))
    detail = reader_client.get(f"/api/v1/articles/{tidal['article_id']}").json()
    assert all(
        content["scope"] != "full"
        for content in detail["content_versions"]
    )
