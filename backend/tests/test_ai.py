"""阶段6：模型配置、真实解读、引用校验、追问和到期清理。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from .conftest import write_headers
from .test_feeds import seed
from .test_ingest import drain_worker


def _save_config(client, base_url="https://example.com/v1", key="test-key-1234"):
    return client.put(
        "/api/v1/me/model-config",
        json={
            "protocol": "openai_chat_completions",
            "base_url": base_url,
            "model_name": "test-model",
            "api_key": key,
        },
        headers={**write_headers(client), "if-none-match": "*"},
    )


def _fake_provider(config, *, api_key, messages, response_json=True):
    quote = "stable generation"
    return (
        {
            "claims": [
                {
                    "claim_id": "c1",
                    "type": "article_statement",
                    "text": "该虚构设施报告了稳定输出。",
                    "citations": [
                        {"segment_key": "summary:p1", "quote": quote}
                    ],
                }
            ],
            "terms": [
                {
                    "term": "tidal",
                    "plain_explanation": "潮汐相关的。",
                    "example": "潮汐能。",
                    "basis_type": "model_knowledge_unverified",
                    "uncertainty": "未取得外部核验资料。",
                }
            ],
            "answer_blocks": [
                {
                    "type": "explanation",
                    "text": "该回答只依据本文摘要。",
                    "citations": [
                        {"segment_key": "summary:p1", "quote": quote}
                    ],
                }
            ],
        },
        {"input_tokens": 10, "output_tokens": 5, "source": "provider"},
    )


def test_model_config_is_encrypted_and_write_only(reader_client):
    from app.db import SessionLocal
    from app.models.ai import ModelConfig

    config = _save_config(reader_client)
    assert config.status_code == 200, config.text
    body = config.json()
    assert body["has_secret"] is True
    assert body["secret_hint"] == "…1234"
    assert "test-key-1234" not in str(body)

    session = SessionLocal()
    try:
        row = session.query(ModelConfig).one()
        assert row.secret_ciphertext != "test-key-1234"
    finally:
        session.close()

    read = reader_client.get("/api/v1/me/model-config")
    assert read.status_code == 200
    assert read.headers["etag"]
    assert "test-key-1234" not in read.text


def test_model_validation_is_explicit_and_records_status(reader_client, monkeypatch):
    saved = _save_config(reader_client)
    assert saved.status_code == 200
    revision = saved.json()["revision"]
    monkeypatch.setattr(
        "app.api.routers.ai.call_chat",
        lambda config, **kwargs: (
            {"ok": True},
            {"input_tokens": 1, "output_tokens": 1, "source": "provider"},
        ),
    )
    validated = reader_client.post(
        "/api/v1/me/model-config/validations",
        json={"revision": revision, "acknowledge_possible_usage": True},
        headers=write_headers(reader_client),
    )
    assert validated.status_code == 200, validated.text
    assert validated.json()["validation_status"] == "succeeded"
    assert validated.headers["etag"]


def test_invalid_citation_is_marked_unresolved(
    reader_client, admin_client, monkeypatch
):
    seed(admin_client, monkeypatch)
    assert _save_config(reader_client).status_code == 200

    def bad_provider(config, *, api_key, messages, response_json=True):
        return (
            {
                "claims": [
                    {
                        "claim_id": "c1",
                        "type": "article_statement",
                        "text": "无法核对的陈述。",
                        "citations": [
                            {
                                "segment_key": "summary:p1",
                                "quote": "this quote is not present",
                            }
                        ],
                    }
                ],
                "terms": [],
            },
            {"input_tokens": 1, "output_tokens": 1, "source": "provider"},
        )

    monkeypatch.setattr("app.ai.service.call_chat", bad_provider)
    articles = reader_client.get("/api/v1/articles").json()["items"]
    target = next(item for item in articles if "Tidal" in item["title"])
    created = reader_client.post(
        "/api/v1/me/ai-runs",
        json={
            "article_id": target["article_id"],
            "article_version_id": target["article_version_id"],
            "generation_mode": "reuse_or_create",
        },
        headers=write_headers(reader_client, "ai-bad-cite-1"),
    ).json()
    drain_worker(rounds=12)
    result = reader_client.get(f"/api/v1/me/ai-runs/{created['run_id']}").json()
    citation = result["claims"][0]["citations"][0]
    assert citation["validation_status"] == "unresolved"
    assert result["quality_status"] == "completed_with_warnings"


def test_explanation_reuses_saved_result_and_marks_citations(
    reader_client, admin_client, monkeypatch
):
    seed(admin_client, monkeypatch)
    assert _save_config(reader_client).status_code == 200
    monkeypatch.setattr("app.ai.service.call_chat", _fake_provider)

    articles = reader_client.get("/api/v1/articles").json()["items"]
    target = next(item for item in articles if "Tidal" in item["title"])
    created = reader_client.post(
        "/api/v1/me/ai-runs",
        json={
            "article_id": target["article_id"],
            "article_version_id": target["article_version_id"],
            "operation": "article_explanation",
            "generation_mode": "reuse_or_create",
            "input_strategy": "prefer_body_allow_summary",
            "output_language": "zh-CN",
        },
        headers=write_headers(reader_client, "ai-explain-1"),
    )
    assert created.status_code == 202, created.text
    run_id = created.json()["run_id"]
    drain_worker(rounds=12)

    result = reader_client.get(f"/api/v1/me/ai-runs/{run_id}")
    assert result.status_code == 200
    body = result.json()
    assert body["state"] == "succeeded"
    assert body["claims"][0]["citations"][0]["validation_status"] == "text_match"
    assert body["terms"][0]["basis_type"] == "model_knowledge_unverified"
    assert body["usage"]["source"] == "provider"
    assert body["retention_until"]

    replay = reader_client.post(
        "/api/v1/me/ai-runs",
        json={
            "article_id": target["article_id"],
            "article_version_id": target["article_version_id"],
            "operation": "article_explanation",
            "generation_mode": "reuse_or_create",
            "input_strategy": "prefer_body_allow_summary",
            "output_language": "zh-CN",
        },
        headers=write_headers(reader_client, "ai-explain-2"),
    )
    assert replay.status_code == 200
    assert replay.json()["reused"] is True
    assert replay.json()["run_id"] == run_id


def test_followup_uses_root_context_and_blocks_concurrent_turn(
    reader_client, admin_client, monkeypatch
):
    seed(admin_client, monkeypatch)
    assert _save_config(reader_client).status_code == 200
    monkeypatch.setattr("app.ai.service.call_chat", _fake_provider)

    articles = reader_client.get("/api/v1/articles").json()["items"]
    target = next(item for item in articles if "Tidal" in item["title"])
    created = reader_client.post(
        "/api/v1/me/ai-runs",
        json={
            "article_id": target["article_id"],
            "article_version_id": target["article_version_id"],
            "operation": "article_explanation",
            "generation_mode": "reuse_or_create",
            "input_strategy": "prefer_body_allow_summary",
            "output_language": "zh-CN",
        },
        headers=write_headers(reader_client, "ai-root-1"),
    ).json()
    drain_worker(rounds=12)
    root = reader_client.get(f"/api/v1/me/ai-runs/{created['run_id']}").json()
    assert root["state"] == "succeeded"

    convo = reader_client.post(
        "/api/v1/me/article-conversations",
        json={"root_run_id": created["run_id"]},
        headers=write_headers(reader_client),
    )
    assert convo.status_code == 201, convo.text
    convo_body = convo.json()
    turn = reader_client.post(
        f"/api/v1/me/article-conversations/{convo_body['id']}/turns",
        json={"question": "这篇报道的证据是什么？"},
        headers={
            **write_headers(reader_client, "ai-turn-1"),
            "if-match": convo_body["etag"],
        },
    )
    assert turn.status_code == 202, turn.text
    current_convo = reader_client.get(
        f"/api/v1/me/article-conversations/{convo_body['id']}"
    ).json()
    busy = reader_client.post(
        f"/api/v1/me/article-conversations/{convo_body['id']}/turns",
        json={"question": "第二个问题"},
        headers={
            **write_headers(reader_client, "ai-turn-2"),
            "if-match": current_convo["etag"],
        },
    )
    assert busy.status_code == 409
    assert busy.json()["code"] == "CONVERSATION_BUSY"

    drain_worker(rounds=16)
    turns = reader_client.get(
        f"/api/v1/me/article-conversations/{convo_body['id']}/turns"
    )
    assert turns.status_code == 200
    turns_body = turns.json()
    assert turns_body
    assert turns_body[0]["run"]["answer_blocks"]


def test_changing_base_url_requires_new_key(reader_client):
    first = _save_config(reader_client)
    assert first.status_code == 200
    etag = first.headers["etag"]
    changed = reader_client.put(
        "/api/v1/me/model-config",
        json={
            "protocol": "openai_chat_completions",
            "base_url": "https://example.org/v1",
            "model_name": "test-model",
        },
        headers={**write_headers(reader_client), "if-match": etag},
    )
    assert changed.status_code == 422
    assert changed.json()["code"] == "MODEL_KEY_REQUIRED"


def test_insufficient_article_does_not_call_model(reader_client, monkeypatch):
    from app.db import SessionLocal
    from app.models.catalog import Article, ArticleVersion

    assert _save_config(reader_client).status_code == 200
    session = SessionLocal()
    try:
        article = Article(display_status="active")
        session.add(article)
        session.flush()
        version = ArticleVersion(
            article_id=article.id,
            version_no=1,
            title="Title only",
            metadata_hash="title-only",
        )
        session.add(version)
        session.flush()
        article.current_version_id = version.id
        session.commit()
        article_id, version_id = article.id, version.id
    finally:
        session.close()

    called = False

    def fail_if_called(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("模型不应被调用")

    monkeypatch.setattr("app.ai.service.call_chat", fail_if_called)
    response = reader_client.post(
        "/api/v1/me/ai-runs",
        json={
            "article_id": str(article_id),
            "article_version_id": str(version_id),
            "generation_mode": "reuse_or_create",
        },
        headers=write_headers(reader_client, "ai-insufficient-1"),
    )
    assert response.status_code == 422
    assert response.json()["code"] == "INSUFFICIENT_INPUT"
    assert called is False


def test_late_reply_does_not_save_after_expiry(
    reader_client, admin_client, monkeypatch
):
    from app.ai.service import execute_ai_job
    from app.db import SessionLocal
    from app.models.ai import AIRun

    seed(admin_client, monkeypatch)
    assert _save_config(reader_client).status_code == 200
    monkeypatch.setattr("app.ai.service.call_chat", _fake_provider)
    articles = reader_client.get("/api/v1/articles").json()["items"]
    target = next(item for item in articles if "Tidal" in item["title"])
    created = reader_client.post(
        "/api/v1/me/ai-runs",
        json={
            "article_id": target["article_id"],
            "article_version_id": target["article_version_id"],
            "generation_mode": "reuse_or_create",
        },
        headers=write_headers(reader_client, "ai-late-1"),
    ).json()

    session = SessionLocal()
    try:
        run = session.get(AIRun, uuid.UUID(created["run_id"]))
        assert run is not None
        run.retention_until = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
        job = SimpleNamespace(
            payload={"run_id": created["run_id"]},
            cancel_requested_at=None,
        )
        result = execute_ai_job(session, job)
        session.refresh(run)
        assert result["state"] == "cancelled"
        assert run.result is None
        assert run.availability == "expired"
    finally:
        session.close()


def test_expire_ai_removes_private_answer_content(
    reader_client, admin_client, monkeypatch
):
    from app.ai.service import expire_ai
    from app.db import SessionLocal
    from app.models.ai import AIRun

    seed(admin_client, monkeypatch)
    assert _save_config(reader_client).status_code == 200
    monkeypatch.setattr("app.ai.service.call_chat", _fake_provider)
    articles = reader_client.get("/api/v1/articles").json()["items"]
    target = next(item for item in articles if "Tidal" in item["title"])
    created = reader_client.post(
        "/api/v1/me/ai-runs",
        json={
            "article_id": target["article_id"],
            "article_version_id": target["article_version_id"],
            "generation_mode": "reuse_or_create",
        },
        headers=write_headers(reader_client, "ai-expire-1"),
    ).json()
    drain_worker(rounds=12)

    session = SessionLocal()
    try:
        run = session.get(AIRun, uuid.UUID(created["run_id"]))
        assert run is not None and run.result is not None
        run.retention_until = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
        expire_ai(session)
    finally:
        session.close()

    expired = reader_client.get(f"/api/v1/me/ai-runs/{created['run_id']}")
    assert expired.status_code == 200
    assert expired.json()["availability"] == "expired"
    assert expired.json()["claims"] == []
    assert expired.json()["answer_blocks"] == []
