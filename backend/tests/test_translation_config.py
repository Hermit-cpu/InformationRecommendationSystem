"""管理端翻译配置：密钥只写不读、加密存储、启用后服务可用。"""

from __future__ import annotations

from .conftest import write_headers


def test_translation_config_is_write_only_and_encrypted(admin_client):
    from app.db import SessionLocal
    from app.models.ai import TranslationConfig
    from app.translate.config import load_translation_config

    initial = admin_client.get("/api/v1/admin/translation-config").json()
    assert initial["has_key"] is False
    assert initial["revision"] == 0

    missing_precondition = admin_client.put(
        "/api/v1/admin/translation-config",
        json={
            "enabled": True,
            "base_url": "https://example.com/v1",
            "model": "test-model",
            "api_key": "secret-value-1234",
        },
        headers=write_headers(admin_client),
    )
    assert missing_precondition.status_code == 400

    created = admin_client.put(
        "/api/v1/admin/translation-config",
        json={
            "enabled": True,
            "base_url": "https://example.com/v1",
            "model": "test-model",
            "api_key": "secret-value-1234",
        },
        headers={
            **write_headers(admin_client),
            "if-none-match": "*",
        },
    )
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["has_key"] is True
    assert body["key_hint"] == "…1234"
    assert "secret-value-1234" not in str(body)

    session = SessionLocal()
    try:
        row = session.get(TranslationConfig, 1)
        assert row is not None
        assert row.secret_ciphertext != "secret-value-1234"
        config = load_translation_config(session)
        assert config is not None
        assert config.api_key == "secret-value-1234"
    finally:
        session.close()

    # 不提供新密钥时保留旧密钥
    updated = admin_client.put(
        "/api/v1/admin/translation-config",
        json={
            "enabled": False,
            "base_url": "https://example.com/v1",
            "model": "test-model-2",
        },
        headers={
            **write_headers(admin_client),
            "if-match": body["etag"],
        },
    )
    assert updated.status_code == 200
    assert updated.json()["has_key"] is True
    assert updated.json()["model"] == "test-model-2"
