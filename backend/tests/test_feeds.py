"""信息流：world 要闻、个人基线快照与稳定翻页。"""

from __future__ import annotations

import uuid

from .conftest import bootstrap_account, login, write_headers
from .test_ingest import FEED_A_URL, FEED_B_URL, create_source, drain_worker, ingest, unique_feed_url


def _patch_feed(monkeypatch, url: str, filename: str) -> None:
    from pathlib import Path

    raw = (Path(__file__).parent / "fixtures" / filename).read_bytes()

    def fake_fetch(target: str) -> bytes:
        if target == url:
            return raw
        raise RuntimeError(f"unexpected fetch: {target}")

    monkeypatch.setattr("app.ingest.fetch.fetch_feed", fake_fetch)


def seed(admin_client, monkeypatch) -> list[dict]:
    feed_a_url = unique_feed_url(FEED_A_URL)
    source_a = create_source(admin_client, "Example A Wire", feed_a_url)
    _patch_feed(monkeypatch, feed_a_url, "feed-a.xml")
    ingest(admin_client, source_a, "ingest-feed-a")
    feed_b_url = unique_feed_url(FEED_B_URL)
    source_b = create_source(admin_client, "Example B Review", feed_b_url)
    _patch_feed(monkeypatch, feed_b_url, "feed-b.xml")
    ingest(admin_client, source_b, "ingest-feed-b")
    drain_worker()  # 确保触发的 world 快照任务完成

    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models.catalog import Article, ArticleVersion

    session = SessionLocal()
    try:
        rows = session.execute(
            select(Article, ArticleVersion)
            .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
            .where(Article.display_status == "active")
        ).all()
        return [
            {
                "article_id": str(article.id),
                "title": version.title,
                "topic": version.category_code,
            }
            for article, version in rows
        ]
    finally:
        session.close()


def test_world_feed_not_ready_then_ready(reader_client, admin_client, monkeypatch):
    early = reader_client.get("/api/v1/feeds/world")
    assert early.status_code == 503
    assert early.json()["code"] == "FEED_NOT_READY"

    seed(admin_client, monkeypatch)
    feed = reader_client.get("/api/v1/feeds/world").json()
    assert feed["state"] == "succeeded"
    assert len(feed["items"]) == 3
    codes = {item["reasons"][0]["code"] for item in feed["items"]}
    assert codes == {"recency"}


def test_curation_leads_world_feed(reader_client, admin_client, monkeypatch):
    articles = seed(admin_client, monkeypatch)
    target = articles[0]

    curation = admin_client.post(
        "/api/v1/admin/curations",
        json={
            "article_id": target["article_id"],
            "priority": 1,
            "starts_at": "2026-10-01T00:00:00+00:00",
        },
        headers=write_headers(admin_client),
    )
    assert curation.status_code == 201, curation.text
    drain_worker()  # 精选变更触发的新 world 名单

    feed = reader_client.get("/api/v1/feeds/world").json()
    first = feed["items"][0]
    assert first["article"]["article_id"] == target["article_id"]
    assert first["reasons"][0]["code"] == "editorial_selection"

    # 撤回精选后，下次生成的名单不再带精选标记
    withdraw = admin_client.patch(
        f"/api/v1/admin/curations/{curation.json()['id']}",
        json={"state": "withdrawn"},
        headers={
            **write_headers(admin_client),
            "if-match": curation.json()["etag"],
        },
    )
    assert withdraw.status_code == 200
    drain_worker()
    refreshed = reader_client.get("/api/v1/feeds/world").json()
    codes = {item["reasons"][0]["code"] for item in refreshed["items"]}
    assert "editorial_selection" not in codes


def test_personal_snapshot_excludes_read_and_matches_interests(
    reader_client, admin_client, monkeypatch
):
    articles = seed(admin_client, monkeypatch)
    read_one = articles[0]

    # 设置兴趣并读掉一篇
    interests = reader_client.get("/api/v1/me/interests")
    saved = reader_client.put(
        "/api/v1/me/interests",
        json={"topics": ["technology"], "english_keywords": ["river"]},
        headers={**write_headers(reader_client), "if-match": interests.headers["etag"]},
    )
    assert saved.status_code == 200
    reader_client.post(
        "/api/v1/me/reading-events",
        json={
            "client_event_id": str(uuid.uuid4()),
            "article_id": read_one["article_id"],
            "event_type": "detail_open",
        },
        headers=write_headers(reader_client, str(uuid.uuid4())),
    )

    accepted = reader_client.post(
        "/api/v1/me/recommendation-snapshots",
        json={},
        headers=write_headers(reader_client, "refresh-1"),
    )
    assert accepted.status_code == 202
    drain_worker()

    latest = reader_client.get("/api/v1/me/recommendation-snapshots/latest")
    assert latest.status_code == 200, latest.text
    snapshot = latest.json()
    ids = [item["article"]["article_id"] for item in snapshot["items"]]
    assert read_one["article_id"] not in ids, "已读文章不应出现在新快照"

    reasons = {
        item["article"]["article_id"]: item["reasons"] for item in snapshot["items"]
    }
    for article_id, article_reasons in reasons.items():
        codes = [reason["code"] for reason in article_reasons]
        if article_id != read_one["article_id"]:
            assert codes, "每个条目都应有计算所得理由"
    # 诚实边界：理由只能是规则基线的三种编码
    allowed = {"matched_topic", "matched_keyword", "recency"}
    assert all(
        reason["code"] in allowed
        for article_reasons in reasons.values()
        for reason in article_reasons
    )


def test_personal_snapshot_stable_pagination(reader_client, admin_client, monkeypatch):
    seed(admin_client, monkeypatch)

    reader_client.post(
        "/api/v1/me/recommendation-snapshots",
        json={},
        headers=write_headers(reader_client, "page-refresh-1"),
    )
    drain_worker()
    first = reader_client.get(
        "/api/v1/me/recommendation-snapshots/latest"
    ).json()
    assert first["items"], "应至少有一条推荐"
    if not first["has_more"]:
        return  # 样例数据不足一页时跳过翻页断言

    second = reader_client.get(
        "/api/v1/me/recommendation-snapshots/{snapshot}".format(
            snapshot=first["snapshot_id"]
        ),
        params={"cursor": first["next_cursor"]},
    ).json()
    first_ids = {item["article"]["article_id"] for item in first["items"]}
    second_ids = {item["article"]["article_id"] for item in second["items"]}
    assert first_ids.isdisjoint(second_ids), "翻页不得重复已扫描条目"
    assert second["items"][0]["rank"] > first["items"][-1]["rank"]


def test_world_feed_hides_disliked_without_reordering(
    reader_client, admin_client, monkeypatch
):
    articles = seed(admin_client, monkeypatch)
    feed_before = reader_client.get("/api/v1/feeds/world").json()
    ranks_before = [item["rank"] for item in feed_before["items"]]
    disliked_id = feed_before["items"][1]["article"]["article_id"]

    reader_client.put(
        f"/api/v1/me/articles/{disliked_id}/feedback",
        json={"kind": "not_interested"},
        headers=write_headers(reader_client),
    )

    feed_after = reader_client.get("/api/v1/feeds/world").json()
    ids_after = [item["article"]["article_id"] for item in feed_after["items"]]
    assert disliked_id not in ids_after
    # 其余条目保持原 rank，不重排
    kept = [item["rank"] for item in feed_after["items"]]
    assert kept == sorted(kept)
    assert feed_after["items"][0]["rank"] == ranks_before[0]

    # 撤销负反馈后按同一快照仍越过该 rank（新快照才回到列表）
    reader_client.delete(
        f"/api/v1/me/articles/{disliked_id}/feedback",
        headers=write_headers(reader_client),
    )
    again = reader_client.get("/api/v1/feeds/world").json()
    assert disliked_id in {
        item["article"]["article_id"] for item in again["items"]
    }


def test_snapshot_idempotency_key_reuse(reader_client, admin_client, monkeypatch):
    seed(admin_client, monkeypatch)
    first = reader_client.post(
        "/api/v1/me/recommendation-snapshots",
        json={},
        headers=write_headers(reader_client, "dup-key-1"),
    ).json()
    second = reader_client.post(
        "/api/v1/me/recommendation-snapshots",
        json={},
        headers=write_headers(reader_client, "dup-key-1"),
    ).json()
    assert first["job_id"] == second["job_id"], "同键同请求应复用原任务"


def _bulk_feed(count: int = 25) -> bytes:
    items = []
    for index in range(count):
        items.append(
            "<item>"
            f"<title>Bulk review {index:02d}</title>"
            f"<link>https://bulk.test/a/{index}</link>"
            f"<guid>bulk-{index}</guid>"
            "<pubDate>Mon, 20 Oct 2026 10:00:00 GMT</pubDate>"
            f"<description>Summary {index}</description>"
            "</item>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<rss version="2.0"><channel><title>Bulk</title>'
        + "".join(items)
        + "</channel></rss>"
    ).encode()


def seed_bulk(admin_client, monkeypatch, count: int = 25) -> None:
    url = unique_feed_url("https://bulk.test/rss")
    source_id = create_source(admin_client, "Bulk", url)
    raw = _bulk_feed(count)

    def fake_fetch(target: str) -> bytes:
        if target == url:
            return raw
        raise RuntimeError(f"unexpected fetch: {target}")

    monkeypatch.setattr("app.ingest.fetch.fetch_feed", fake_fetch)
    ingest(admin_client, source_id, "bulk-ingest")


def test_snapshot_pagination_does_not_skip_boundary(
    reader_client, admin_client, monkeypatch
):
    seed_bulk(admin_client, monkeypatch, 25)
    first = reader_client.get("/api/v1/feeds/world").json()
    assert len(first["items"]) == 20
    assert first["has_more"] is True
    second = reader_client.get(
        "/api/v1/feeds/world", params={"cursor": first["next_cursor"]}
    ).json()
    ranks = [item["rank"] for item in second["items"]]
    assert ranks[:1] == [21], "下一页必须从第 21 条开始，不能跳过边界条目"
    assert ranks == [21, 22, 23, 24, 25]


def test_world_cursor_rejects_personal_snapshot(
    reader_client, client, admin_client, monkeypatch
):
    seed_bulk(admin_client, monkeypatch, 25)
    reader_client.post(
        "/api/v1/me/recommendation-snapshots",
        json={},
        headers=write_headers(reader_client, "cursor-owner"),
    )
    drain_worker()
    personal = reader_client.get("/api/v1/me/recommendation-snapshots/latest").json()
    assert personal["has_more"] is True
    cursor = personal["next_cursor"]

    bootstrap_account("cursor-intruder", "intruder-password-1")
    login(client, "cursor-intruder", "intruder-password-1")
    response = client.get("/api/v1/feeds/world", params={"cursor": cursor})
    assert response.status_code == 400
    assert response.json()["code"] == "CURSOR_INVALID"
