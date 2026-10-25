"""认证与会话：csrf、登录、改密、注销与防伪。

口令基值从环境变量 INFOSYS_TEST_PASSWORD_BASE 读取，
默认值仅用于本地测试库中的临时账号，与任何真实系统无关。
"""

from __future__ import annotations

import os

from .conftest import bootstrap_account, login, write_headers


def throwaway_password(suffix: str) -> str:
    base = os.environ.get("INFOSYS_TEST_PASSWORD_BASE", "local-test-only-1")
    return f"{base}-{suffix}"


def test_login_failure_is_generic(client):
    csrf = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "ghost", "password": throwaway_password("ghost")},
        headers={"x-csrf-token": csrf, "origin": "http://testserver"},
    )
    assert response.status_code == 401
    body = response.json()
    assert body["code"] == "INVALID_CREDENTIALS"
    # 不区分“用户不存在”与“密码错误”
    assert "不存在" not in body["detail"]


def test_write_without_csrf_rejected(client):
    bootstrap_account("plain-reader", throwaway_password("plain"))
    csrf = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "plain-reader", "password": throwaway_password("plain")},
        headers={"x-csrf-token": csrf, "origin": "http://testserver"},
    )
    assert response.status_code == 200
    # 无防伪头的写请求必须被拒绝
    no_csrf = client.put(
        "/api/v1/me/interests",
        json={"topics": [], "english_keywords": []},
        headers={"origin": "http://testserver"},
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["code"] == "CSRF_INVALID"


def test_must_change_password_gates_business(client):
    initial = throwaway_password("temp")
    rotated = throwaway_password("temp-new")
    bootstrap_account("temp-user", initial, must_change=True)
    login(client, "temp-user", initial)
    blocked = client.get("/api/v1/articles")
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "PASSWORD_CHANGE_REQUIRED"

    changed = client.put(
        "/api/v1/me/password",
        json={"current_password": initial, "new_password": rotated},
        headers=write_headers(client),
    )
    assert changed.status_code == 200
    # 改密后旧会话全部失效
    session = client.get("/api/v1/auth/session").json()
    assert session["authenticated"] is False
    login(client, "temp-user", rotated)
    ok = client.get("/api/v1/articles")
    assert ok.status_code == 200


def test_password_change_revokes_sessions(client):
    current = throwaway_password("multi")
    rotated = throwaway_password("multi-new")
    bootstrap_account("multi-session", current)
    login(client, "multi-session", current)
    changed = client.put(
        "/api/v1/me/password",
        json={"current_password": current, "new_password": rotated},
        headers=write_headers(client),
    )
    assert changed.status_code == 200
    session = client.get("/api/v1/auth/session").json()
    assert session["authenticated"] is False


def test_logout_revokes_session(reader_client):
    logout = reader_client.post(
        "/api/v1/auth/logout", headers=write_headers(reader_client)
    )
    assert logout.status_code == 200
    session = reader_client.get("/api/v1/auth/session").json()
    assert session["authenticated"] is False


def test_wrong_current_password_rejected(reader_client):
    response = reader_client.put(
        "/api/v1/me/password",
        json={
            "current_password": throwaway_password("wrong"),
            "new_password": throwaway_password("wrong-new"),
        },
        headers=write_headers(reader_client),
    )
    assert response.status_code == 403
    assert response.json()["code"] == "INVALID_CREDENTIALS"


def test_anonymous_business_api_requires_login(client):
    response = client.get("/api/v1/articles")
    assert response.status_code == 401
    assert response.json()["code"] == "AUTHENTICATION_REQUIRED"


def test_login_throttle_cannot_be_bypassed_with_new_session():
    from fastapi.testclient import TestClient

    from app.main import app

    bootstrap_account("throttle-user", throwaway_password("throttle"))

    def attempt(test_client: TestClient, password: str):
        csrf = test_client.get("/api/v1/auth/csrf").json()["csrf_token"]
        return test_client.post(
            "/api/v1/auth/login",
            json={"username": "throttle-user", "password": password},
            headers={"x-csrf-token": csrf, "origin": "http://testserver"},
        )

    first = TestClient(app)
    with first:
        statuses = [
            attempt(first, throwaway_password("wrong")).status_code
            for _ in range(11)
        ]
    assert statuses[:10] == [401] * 10
    assert statuses[10] == 429

    # 换客户端、换 cookie 后仍按账号命中同一窗口
    second = TestClient(app)
    with second:
        blocked = attempt(second, throwaway_password("wrong"))
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "TOO_MANY_ATTEMPTS"
