"""pytest 入口：先准备测试库，再提供客户端与登录夹具。"""

from __future__ import annotations

from .database import setup_test_database

setup_test_database()

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

# 清表顺序：子表在前，避免外键约束阻塞
_TEARDOWN_ORDER = "feed_items feed_snapshots curations ingest_items ingest_batches user_events favorite_group_items favorites favorite_groups notes user_article_states user_interests ai_turns ai_conversations ai_runs ai_inputs model_configs translation_config job_attempts idempotency_records audit_events article_url_keys article_media content_versions article_versions article_origins articles sources runtime_config algorithm_configs feature_models artifacts jobs sessions login_throttles users"


@pytest.fixture(autouse=True)
def _clean_tables():
    """每个测试结束后清空业务表，保证测试相互独立。"""
    yield
    from app import models
    from app.db import Base, SessionLocal

    model_by_table = {
        cls.__tablename__: cls
        for cls in vars(models).values()
        if isinstance(cls, type) and issubclass(cls, Base) and cls is not Base
    }
    session = SessionLocal()
    try:
        # articles 与 article_versions 互相引用：先清空当前版本指针
        session.query(models.Article).update(
            {"current_version_id": None}, synchronize_session=False
        )
        for name in _TEARDOWN_ORDER.split():
            session.query(model_by_table[name]).delete(synchronize_session=False)
        session.commit()
    finally:
        session.close()
    from app.cli import ensure_runtime_config

    ensure_runtime_config()


@pytest.fixture()
def client() -> TestClient:
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def db_session():
    from app.db import SessionLocal

    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def bootstrap_account(
    username: str,
    password: str,
    role: str = "reader",
    must_change: bool = False,
) -> None:
    """直接建号供测试使用（绕开必须改密的交互流程）。"""
    from sqlalchemy import select

    from app.core.security import hash_password
    from app.db import SessionLocal
    from app.models.account import User

    session = SessionLocal()
    try:
        existing = session.execute(
            select(User).where(User.username_key == username.lower())
        ).scalar_one_or_none()
        if existing is None:
            session.add(
                User(
                    username=username,
                    username_key=username.lower(),
                    display_name=username,
                    password_hash=hash_password(password),
                    role=role,
                    must_change_password=must_change,
                )
            )
            session.commit()
    finally:
        session.close()


def login(client: TestClient, username: str, password: str) -> dict:
    """完整登录流程：csrf → login；返回响应并保留会话 cookie。"""
    csrf = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
        headers={"x-csrf-token": csrf, "origin": "http://testserver"},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _fresh_client() -> TestClient:
    from app.main import app

    return TestClient(app)


@pytest.fixture()
def admin_client() -> TestClient:
    client = _fresh_client()
    with client:
        bootstrap_account("test-admin", "admin-password-1", role="admin")
        login(client, "test-admin", "admin-password-1")
        yield client


@pytest.fixture()
def reader_client() -> TestClient:
    client = _fresh_client()
    with client:
        bootstrap_account("test-reader", "reader-password-1", role="reader")
        login(client, "test-reader", "reader-password-1")
        yield client


def csrf_of(client: TestClient) -> str:
    return client.get("/api/v1/auth/csrf").json()["csrf_token"]


def write_headers(client: TestClient, idempotency_key: str | None = None) -> dict:
    headers = {
        "x-csrf-token": csrf_of(client),
        "origin": "http://testserver",
    }
    if idempotency_key:
        headers["idempotency-key"] = idempotency_key
    return headers
