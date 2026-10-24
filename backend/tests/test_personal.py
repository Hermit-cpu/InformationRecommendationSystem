"""个人数据：阅读事件幂等、未读、反馈、收藏多组、笔记冲突与跨账号隔离。"""

from __future__ import annotations

import uuid

from .conftest import bootstrap_account, login, write_headers
from .test_ingest import FEED_A_URL, create_source, drain_worker, ingest, unique_feed_url


def _patch_feed(monkeypatch, url: str, filename: str) -> None:
    from pathlib import Path

    raw = (Path(__file__).parent / "fixtures" / filename).read_bytes()

    def fake_fetch(target: str) -> bytes:
        if target == url:
            return raw
        raise RuntimeError(f"unexpected fetch: {target}")

    monkeypatch.setattr("app.ingest.fetch.fetch_feed", fake_fetch)


def seed_articles(admin_client, monkeypatch) -> list[str]:
    feed_url = unique_feed_url(FEED_A_URL)
    source_id = create_source(admin_client, "Example A Wire", feed_url)
    _patch_feed(monkeypatch, feed_url, "feed-a.xml")
    ingest(admin_client, source_id, "ingest-personal-1")
    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models.catalog import Article

    session = SessionLocal()
    try:
        ids = [
            str(row)
            for row in session.execute(
                select(Article.id).where(Article.display_status == "active")
            ).scalars()
        ]
    finally:
        session.close()
    return ids


def test_reading_event_is_idempotent(reader_client, monkeypatch, admin_client):
    article_ids = seed_articles(admin_client, monkeypatch)
    article_id = article_ids[0]
    event_id = str(uuid.uuid4())

    first = reader_client.post(
        "/api/v1/me/reading-events",
        json={
            "client_event_id": event_id,
            "article_id": article_id,
            "event_type": "detail_open",
        },
        headers=write_headers(reader_client, event_id),
    )
    assert first.status_code == 200
    assert first.json()["is_read"] is True

    # 网络重发同一事件：不重复记录，仍返回已读
    replay = reader_client.post(
        "/api/v1/me/reading-events",
        json={
            "client_event_id": event_id,
            "article_id": article_id,
            "event_type": "detail_open",
        },
        headers=write_headers(reader_client, event_id),
    )
    assert replay.status_code == 200

    from sqlalchemy import func, select

    from app.db import SessionLocal
    from app.models.personal import UserEvent

    session = SessionLocal()
    try:
        count = session.scalar(
            select(func.count(UserEvent.id)).where(
                UserEvent.client_event_id == uuid.UUID(event_id)
            )
        )
    finally:
        session.close()
    assert count == 1

    history = reader_client.get("/api/v1/me/history").json()
    assert len(history["items"]) == 1

    # 标为未读：历史保留
    unread = reader_client.put(
        f"/api/v1/me/articles/{article_id}/read-state",
        json={"is_read": False},
        headers=write_headers(reader_client),
    )
    assert unread.status_code == 200
    assert unread.json()["viewer_state"]["is_read"] is False
    history_after = reader_client.get("/api/v1/me/history").json()
    assert len(history_after["items"]) == 1


def test_feedback_set_and_remove(reader_client, monkeypatch, admin_client):
    article_ids = seed_articles(admin_client, monkeypatch)
    article_id = article_ids[0]

    set_response = reader_client.put(
        f"/api/v1/me/articles/{article_id}/feedback",
        json={"kind": "not_interested"},
        headers=write_headers(reader_client),
    )
    assert set_response.status_code == 200
    assert set_response.json()["feedback"] is True

    listing = reader_client.get("/api/v1/articles").json()
    ids = [item["article_id"] for item in listing["items"]]
    assert article_id not in ids, "负反馈后应从公共列表隐藏"

    feedback_list = reader_client.get("/api/v1/me/feedback").json()
    assert len(feedback_list["items"]) == 1

    removed = reader_client.delete(
        f"/api/v1/me/articles/{article_id}/feedback",
        headers=write_headers(reader_client),
    )
    assert removed.status_code == 200
    assert removed.json()["feedback"] is False
    # 撤销后恢复可见
    listing_after = reader_client.get("/api/v1/articles").json()
    assert article_id in {item["article_id"] for item in listing_after["items"]}


def test_favorites_multi_group_semantics(reader_client, monkeypatch, admin_client):
    article_ids = seed_articles(admin_client, monkeypatch)
    article_id = article_ids[0]

    favorite = reader_client.put(
        f"/api/v1/me/articles/{article_id}/favorite", headers=write_headers(reader_client)
    ).json()
    assert favorite["group_ids"] == []

    tech = reader_client.post(
        "/api/v1/me/favorite-groups",
        json={"name": "科技组"},
        headers=write_headers(reader_client),
    ).json()
    learning = reader_client.post(
        "/api/v1/me/favorite-groups",
        json={"name": "学习组"},
        headers=write_headers(reader_client),
    ).json()

    assigned = reader_client.put(
        f"/api/v1/me/articles/{article_id}/favorite/groups",
        json={"group_ids": [tech["id"], learning["id"]]},
        headers={**write_headers(reader_client), "if-match": favorite["etag"]},
    ).json()
    assert set(assigned["group_ids"]) == {tech["id"], learning["id"]}

    groups = reader_client.get("/api/v1/me/favorite-groups").json()
    assert all(group["count"] == 1 for group in groups)

    # 删除“科技组”只解除该组关系；收藏仍在“学习组”，笔记不受影响
    deleted = reader_client.delete(
        f"/api/v1/me/favorite-groups/{tech['id']}",
        headers={**write_headers(reader_client), "if-match": tech["etag"]},
    ).json()
    assert deleted == {"removed_relations": 1, "retained_favorites": 1}

    state = reader_client.get(f"/api/v1/me/articles/{article_id}/state").json()
    assert state["group_ids"] == [learning["id"]]
    assert state["viewer_state"]["is_favorited"] is True

    # 收藏只有一份：重复 PUT 不产生第二条
    again = reader_client.put(
        f"/api/v1/me/articles/{article_id}/favorite", headers=write_headers(reader_client)
    ).json()
    assert again["favorite_id"] == favorite["favorite_id"]

    # 关键词搜索收藏（回归：连接条件缺失会导致 500）
    searched = reader_client.get(
        "/api/v1/me/favorites", params={"q": "tidal"}
    ).json()
    assert searched["items"], "按标题关键词应能搜到收藏"

    # 取消收藏：组关系清除，但已写的笔记保留
    note = reader_client.put(
        f"/api/v1/me/articles/{article_id}/note",
        json={"body": "留个记录"},
        headers={**write_headers(reader_client), "if-none-match": "*"},
    ).json()
    reader_client.delete(
        f"/api/v1/me/articles/{article_id}/favorite",
        headers=write_headers(reader_client),
    )
    state_after = reader_client.get(f"/api/v1/me/articles/{article_id}/state").json()
    assert state_after["viewer_state"]["is_favorited"] is False
    assert state_after["group_ids"] == []
    assert state_after["note_status"] == "active"


def test_note_conflict_and_deleted_shell(reader_client, monkeypatch, admin_client):
    article_ids = seed_articles(admin_client, monkeypatch)
    article_id = article_ids[0]

    created = reader_client.put(
        f"/api/v1/me/articles/{article_id}/note",
        json={"body": "第一版"},
        headers={**write_headers(reader_client), "if-none-match": "*"},
    )
    assert created.status_code == 200
    etag = created.headers["etag"]

    # 旧版本标签页用过期 ETag 保存：必须 412，不允许覆盖
    stale = reader_client.put(
        f"/api/v1/me/articles/{article_id}/note",
        json={"body": "旧页面内容"},
        headers={**write_headers(reader_client), "if-match": '"note-fake-r1"'},
    )
    assert stale.status_code == 412
    assert stale.json()["code"] == "REVISION_CONFLICT"

    current = reader_client.get(f"/api/v1/me/articles/{article_id}/note")
    assert current.json()["body"] == "第一版"

    # 删除后正文为空壳；旧 ETag 不能复活内容
    deleted = reader_client.delete(
        f"/api/v1/me/articles/{article_id}/note",
        headers={**write_headers(reader_client), "if-match": current.headers["etag"]},
    ).json()
    assert deleted["status"] == "deleted"
    assert deleted["body"] is None

    revive = reader_client.put(
        f"/api/v1/me/articles/{article_id}/note",
        json={"body": "复活内容"},
        headers={**write_headers(reader_client), "if-match": etag},
    )
    assert revive.status_code == 412, "删除空壳后的旧 ETag 不能写回"

    # 拿到空壳的新 ETag 后可显式重建
    shell = reader_client.get(f"/api/v1/me/articles/{article_id}/note")
    rebuilt = reader_client.put(
        f"/api/v1/me/articles/{article_id}/note",
        json={"body": "重建"},
        headers={**write_headers(reader_client), "if-match": shell.headers["etag"]},
    )
    assert rebuilt.status_code == 200
    assert rebuilt.json()["body"] == "重建"


def test_cross_user_isolation(reader_client, client, monkeypatch, admin_client):
    article_ids = seed_articles(admin_client, monkeypatch)
    article_id = article_ids[0]

    reader_client.post(
        "/api/v1/me/reading-events",
        json={
            "client_event_id": str(uuid.uuid4()),
            "article_id": article_id,
            "event_type": "detail_open",
        },
        headers=write_headers(reader_client, str(uuid.uuid4())),
    )
    reader_client.put(
        f"/api/v1/me/articles/{article_id}/favorite", headers=write_headers(reader_client)
    )
    reader_client.put(
        f"/api/v1/me/articles/{article_id}/note",
        json={"body": "用户 A 的笔记"},
        headers={**write_headers(reader_client), "if-none-match": "*"},
    )

    bootstrap_account("test-reader-b", "reader-password-1")
    login(client, "test-reader-b", "reader-password-1")

    state = client.get(f"/api/v1/me/articles/{article_id}/state").json()
    assert state["viewer_state"]["is_read"] is False
    assert state["viewer_state"]["is_favorited"] is False
    assert state["note_status"] == "none"

    history = client.get("/api/v1/me/history").json()
    assert history["items"] == []

    note = client.get(f"/api/v1/me/articles/{article_id}/note")
    assert note.status_code == 404


def test_interests_validation_and_revision(reader_client):
    initial = reader_client.get("/api/v1/me/interests")
    assert initial.status_code == 200
    etag = initial.headers["etag"]

    unknown = reader_client.put(
        "/api/v1/me/interests",
        json={"topics": ["not-a-topic"], "english_keywords": []},
        headers={**write_headers(reader_client), "if-match": etag},
    )
    assert unknown.status_code == 422

    saved = reader_client.put(
        "/api/v1/me/interests",
        json={
            "topics": ["technology", "science"],
            "english_keywords": ["Tidal", "tidal"],
        },
        headers={**write_headers(reader_client), "if-match": etag},
    )
    assert saved.status_code == 200
    body = saved.json()
    assert body["topics"] == ["technology", "science"]
    assert len(body["english_keywords"]) == 1, "关键词应去重"

    stale = reader_client.put(
        "/api/v1/me/interests",
        json={"topics": [], "english_keywords": []},
        headers={**write_headers(reader_client), "if-match": etag},
    )
    assert stale.status_code == 412
