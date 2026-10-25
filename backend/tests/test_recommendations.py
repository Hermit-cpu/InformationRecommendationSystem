"""阶段5：特征模型、内容/混合快照与真实理由。"""

from __future__ import annotations

from .conftest import write_headers
from .test_feeds import seed
from .test_ingest import drain_worker


def _activate_hybrid(admin_client, runtime):
    config = admin_client.post(
        "/api/v1/admin/algorithm-configs",
        json={
            "algorithm": "hybrid",
            "parameters": {
                "weights": {
                    "relevance": 0.55,
                    "popularity": 0.15,
                    "freshness": 0.30,
                    "similar_dislike": 0.20,
                },
                "exploration_ratio": 0.1,
            },
        },
        headers=write_headers(admin_client),
    ).json()
    switched = admin_client.patch(
        "/api/v1/admin/runtime-config",
        json={"recommendations_algorithm_id": config["id"]},
        headers={**write_headers(admin_client), "if-match": runtime["etag"]},
    )
    assert switched.status_code == 200, switched.text
    return config


def test_feature_model_and_hybrid_snapshot(reader_client, admin_client, monkeypatch):
    seed(admin_client, monkeypatch)
    feature = admin_client.post(
        "/api/v1/admin/feature-models",
        json={"activate": True},
        headers=write_headers(admin_client),
    )
    assert feature.status_code == 201, feature.text
    body = feature.json()
    assert body["document_count"] >= 3
    assert body["vocabulary_size"] > 0
    assert body["active"] is True

    runtime = admin_client.get("/api/v1/admin/runtime-config").json()
    assert runtime["feature_model_id"] == body["id"]
    _activate_hybrid(admin_client, runtime)

    reader_client.put(
        "/api/v1/me/interests",
        json={"topics": ["technology"], "english_keywords": ["tidal"]},
        headers={
            **write_headers(reader_client),
            "if-match": reader_client.get("/api/v1/me/interests").headers["etag"],
        },
    )
    accepted = reader_client.post(
        "/api/v1/me/recommendation-snapshots",
        json={},
        headers=write_headers(reader_client, "hybrid-refresh-1"),
    )
    assert accepted.status_code == 202, accepted.text
    drain_worker()
    latest = reader_client.get("/api/v1/me/recommendation-snapshots/latest")
    assert latest.status_code == 200, latest.text
    snapshot = latest.json()
    assert snapshot["algorithm"] == "hybrid"
    assert snapshot["items"]
    codes = {
        reason["code"]
        for item in snapshot["items"]
        for reason in item["reasons"]
    }
    assert "content_similarity" in codes


def test_similar_articles_use_feature_model(reader_client, admin_client, monkeypatch):
    seed(admin_client, monkeypatch)
    feature = admin_client.post(
        "/api/v1/admin/feature-models",
        json={"activate": True},
        headers=write_headers(admin_client),
    )
    assert feature.status_code == 201

    articles = reader_client.get("/api/v1/articles").json()["items"]
    target = next(item for item in articles if "Tidal" in item["title"])
    similar = reader_client.get(
        f"/api/v1/articles/{target['article_id']}/similar"
    )
    assert similar.status_code == 200
    items = similar.json()
    assert items
    assert all("similarity" in item for item in items)
    assert all(item["article_id"] != target["article_id"] for item in items)


def test_content_snapshot_cold_start_is_labeled(reader_client, admin_client, monkeypatch):
    seed(admin_client, monkeypatch)
    feature = admin_client.post(
        "/api/v1/admin/feature-models",
        json={"activate": True},
        headers=write_headers(admin_client),
    )
    assert feature.status_code == 201
    config = admin_client.post(
        "/api/v1/admin/algorithm-configs",
        json={
            "algorithm": "content_based",
            "parameters": {"max_items": 60, "exploration_ratio": 0.1},
        },
        headers=write_headers(admin_client),
    ).json()
    runtime = admin_client.get("/api/v1/admin/runtime-config").json()
    switched = admin_client.patch(
        "/api/v1/admin/runtime-config",
        json={"recommendations_algorithm_id": config["id"]},
        headers={**write_headers(admin_client), "if-match": runtime["etag"]},
    )
    assert switched.status_code == 200
    accepted = reader_client.post(
        "/api/v1/me/recommendation-snapshots",
        json={},
        headers=write_headers(reader_client, "cold-start-1"),
    )
    assert accepted.status_code == 202
    drain_worker()
    latest = reader_client.get("/api/v1/me/recommendation-snapshots/latest")
    assert latest.status_code == 200
    body = latest.json()
    # 有特征模型但没有兴趣/历史时，内容推荐仍可运行并标记冷启动
    assert body["algorithm"] == "content_based"
    assert body["items"]
    assert all(
        reason["code"] != "content_similarity"
        for item in body["items"]
        for reason in item["reasons"]
    )


def test_content_snapshot_without_feature_model_falls_back(
    reader_client, admin_client, monkeypatch
):
    seed(admin_client, monkeypatch)
    config = admin_client.post(
        "/api/v1/admin/algorithm-configs",
        json={"algorithm": "content_based", "parameters": {"max_items": 60}},
        headers=write_headers(admin_client),
    ).json()
    runtime = admin_client.get("/api/v1/admin/runtime-config").json()
    admin_client.patch(
        "/api/v1/admin/runtime-config",
        json={"recommendations_algorithm_id": config["id"]},
        headers={**write_headers(admin_client), "if-match": runtime["etag"]},
    )
    accepted = reader_client.post(
        "/api/v1/me/recommendation-snapshots",
        json={},
        headers=write_headers(reader_client, "fallback-1"),
    )
    assert accepted.status_code == 202
    drain_worker()
    latest = reader_client.get("/api/v1/me/recommendation-snapshots/latest")
    assert latest.status_code == 200
    assert latest.json()["algorithm"] == "rule_based"


def test_orchestration_adds_exploration_reason():
    from types import SimpleNamespace

    from app.feedgen.personal import _select_with_orchestration

    infos = []
    for index in range(20):
        infos.append(
            {
                "article": SimpleNamespace(id=f"a{index}"),
                "version": SimpleNamespace(id=f"v{index}"),
                "score": 10.0 - index,
                "components": {},
                "reasons": [{"code": "recency", "message": "x", "basis": {}}],
                "source_id": f"s{index}",
                "topic_code": "world" if index % 2 == 0 else "culture",
                "exploration": False,
            }
        )
    selected = _select_with_orchestration(
        infos,
        max_items=12,
        exploration_target=2,
        topic_codes={"technology"},
        source_cap=None,
    )
    assert any(item["exploration"] for item in selected)
    assert any(
        reason["code"] == "exploration"
        for item in selected
        for reason in item["reasons"]
    )


def test_feature_model_requires_articles(admin_client):
    response = admin_client.post(
        "/api/v1/admin/feature-models",
        json={"activate": False},
        headers=write_headers(admin_client),
    )
    assert response.status_code == 409
    assert response.json()["code"] == "NO_ACTIVE_ARTICLES"
