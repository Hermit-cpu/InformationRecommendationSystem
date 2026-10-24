"""管理端：账号管理、审计与 AI 域诚实状态。"""

from __future__ import annotations

import os

from .conftest import bootstrap_account, login, write_headers


def throwaway_password(suffix: str) -> str:
    base = os.environ.get("INFOSYS_TEST_PASSWORD_BASE", "local-test-only-1")
    return f"{base}-{suffix}"


def test_create_account_and_role_change(admin_client):
    created = admin_client.post(
        "/api/v1/admin/users",
        json={
            "username": "new-reader",
            "display_name": "新读者",
            "role": "reader",
            "initial_password": throwaway_password("new-reader"),
        },
        headers=write_headers(admin_client),
    )
    assert created.status_code == 201
    account = created.json()
    assert account["must_change_password"] is True

    # 非法用户名被拒绝
    bad = admin_client.post(
        "/api/v1/admin/users",
        json={
            "username": "不合法名字",
            "display_name": "x",
            "role": "reader",
            "initial_password": throwaway_password("bad"),
        },
        headers=write_headers(admin_client),
    )
    assert bad.status_code == 422

    # 重名冲突
    duplicate = admin_client.post(
        "/api/v1/admin/users",
        json={
            "username": "new-reader",
            "display_name": "重复",
            "role": "reader",
            "initial_password": throwaway_password("dup"),
        },
        headers=write_headers(admin_client),
    )
    assert duplicate.status_code == 409


def test_last_admin_protected(admin_client):
    admins = admin_client.get("/api/v1/admin/users").json()
    the_admin = next(
        account for account in admins if "admin" in account["roles"]
    )
    demote = admin_client.patch(
        f"/api/v1/admin/users/{the_admin['id']}",
        json={"role": "reader"},
        headers={**write_headers(admin_client), "if-match": the_admin["etag"]},
    )
    assert demote.status_code == 409
    assert demote.json()["code"] == "LAST_ADMIN_PROTECTED"

    disable = admin_client.patch(
        f"/api/v1/admin/users/{the_admin['id']}",
        json={"status": "disabled"},
        headers={**write_headers(admin_client), "if-match": the_admin["etag"]},
    )
    assert disable.status_code == 409


def test_password_reset_message_and_revocation(admin_client, client):
    bootstrap_account("reset-target", throwaway_password("reset"))
    login(client, "reset-target", throwaway_password("reset"))
    session_before = client.get("/api/v1/auth/session").json()
    assert session_before["authenticated"] is True

    target = next(
        account
        for account in admin_client.get("/api/v1/admin/users").json()
        if account["username"] == "reset-target"
    )
    reset = admin_client.post(
        f"/api/v1/admin/users/{target['id']}/password-resets",
        json={},
        headers=write_headers(admin_client, "reset-key-1"),
    )
    assert reset.status_code == 200
    message = reset.json()["message"]
    assert "新临时密码" in message
    # 旧会话被撤销
    session_after = client.get("/api/v1/auth/session").json()
    assert session_after["authenticated"] is False

    # 同一幂等键重复请求不再次重置
    replay = admin_client.post(
        f"/api/v1/admin/users/{target['id']}/password-resets",
        json={},
        headers=write_headers(admin_client, "reset-key-1"),
    )
    assert replay.status_code == 200
    assert "仅在首次响应" in replay.json()["message"]


def test_audit_events_recorded(admin_client):
    admin_client.post(
        "/api/v1/admin/users",
        json={
            "username": "audited-reader",
            "display_name": "审计对象",
            "role": "reader",
            "initial_password": throwaway_password("audited"),
        },
        headers=write_headers(admin_client),
    )
    events = admin_client.get("/api/v1/admin/audit-events").json()
    actions = {event["action"] for event in events}
    assert "user.created" in actions
    actor = next(event["actor"] for event in events if event["action"] == "user.created")
    assert actor == "test-admin"


def test_ai_domain_is_honestly_unimplemented(reader_client):
    protocols = reader_client.get("/api/v1/model-protocols").json()
    assert protocols == [], "未实现的协议不得出现在清单中"

    config = reader_client.get("/api/v1/me/model-config")
    assert config.status_code == 404

    save = reader_client.put(
        "/api/v1/me/model-config",
        json={
            "protocol": "openai_chat_completions",
            "base_url": "https://example.invalid/v1",
            "model_name": "test",
            "acknowledge_possible_usage": True,
        },
        headers=write_headers(reader_client),
    )
    assert save.status_code == 501
    assert save.json()["code"] == "AI_NOT_IMPLEMENTED"

    run = reader_client.post(
        "/api/v1/me/ai-runs",
        json={},
        headers=write_headers(reader_client, "ai-key-1"),
    )
    assert run.status_code == 409
    assert run.json()["code"] == "MODEL_CONFIG_REQUIRED"

    runs = reader_client.get("/api/v1/me/ai-runs").json()
    assert runs == []


def test_experiments_honestly_empty(admin_client):
    datasets = admin_client.get("/api/v1/admin/dataset-versions").json()
    assert datasets == []
    runs = admin_client.get("/api/v1/admin/experiment-runs").json()
    assert runs == []
    create = admin_client.post(
        "/api/v1/admin/experiment-runs",
        json={},
        headers=write_headers(admin_client, "exp-1"),
    )
    assert create.status_code == 501
    comparison = admin_client.get("/api/v1/admin/experiment-comparisons").json()
    assert comparison["comparable"] is False


def test_runtime_and_algorithm_configs(admin_client):
    configs = admin_client.get("/api/v1/admin/algorithm-configs").json()
    assert configs, "初始化应已建立默认规则基线配置"
    active = [config for config in configs if config["status"] == "active"]
    assert active

    runtime = admin_client.get("/api/v1/admin/runtime-config").json()
    assert runtime["recommendations_algorithm_id"] == runtime["world_algorithm_id"]

    created = admin_client.post(
        "/api/v1/admin/algorithm-configs",
        json={"algorithm": "hybrid", "parameters": {"note": "阶段5验证"}},
        headers=write_headers(admin_client),
    ).json()
    switched = admin_client.patch(
        "/api/v1/admin/runtime-config",
        json={"recommendations_algorithm_id": created["id"]},
        headers={**write_headers(admin_client), "if-match": runtime["etag"]},
    )
    assert switched.status_code == 200
    assert switched.json()["recommendations_algorithm_id"] == created["id"]
