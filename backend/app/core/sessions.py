"""会话创建、轮换、撤销与 Cookie 管理。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models.account import SessionRow, User
from .security import generate_token, token_hash


def _cookie_params() -> dict:
    settings = get_settings()
    return {
        "key": settings.session_cookie_name,
        "secure": settings.cookie_secure,
        "httponly": True,
        "samesite": "lax",
        "path": "/",
        "domain": settings.cookie_domain,
    }


def create_session(
    db: Session, *, kind: str, user_id: uuid.UUID | None = None
) -> tuple[SessionRow, str, str]:
    """创建会话，返回（行, 会话令牌, CSRF 令牌）。数据库只保存摘要。"""
    token = generate_token()
    csrf = generate_token()
    row = SessionRow(
        kind=kind,
        user_id=user_id,
        token_hash=token_hash(token),
        csrf_hash=token_hash(csrf),
        expires_at=datetime.now(UTC)
        + timedelta(
            seconds=(
                get_settings().preauth_ttl_seconds
                if kind == "preauth"
                else get_settings().session_ttl_seconds
            )
        ),
    )
    db.add(row)
    db.flush()
    return row, token, csrf


def set_session_cookie(response: Response, token: str, max_age: int) -> None:
    params = _cookie_params()
    key = params.pop("key")
    response.set_cookie(key, token, max_age=max_age, **params)


def clear_session_cookie(response: Response) -> None:
    params = _cookie_params()
    key = params.pop("key")
    response.delete_cookie(key, **params)


def load_session(db: Session, request: Request) -> SessionRow | None:
    token = request.cookies.get(get_settings().session_cookie_name)
    if not token:
        return None
    row = db.execute(
        select(SessionRow).where(SessionRow.token_hash == token_hash(token))
    ).scalar_one_or_none()
    if row is None or row.revoked_at is not None:
        return None
    if row.expires_at <= datetime.now(UTC):
        return None
    return row


def rotate_session(db: Session, row: SessionRow) -> tuple[str, str]:
    """登录成功后轮换令牌：旧令牌立即失效，返回新令牌对。"""
    new_token = generate_token()
    new_csrf = generate_token()
    row.revoked_at = datetime.now(UTC)
    settings = get_settings()
    replacement = SessionRow(
        kind="authenticated",
        user_id=row.user_id,
        token_hash=token_hash(new_token),
        csrf_hash=token_hash(new_csrf),
        expires_at=datetime.now(UTC)
        + timedelta(seconds=settings.session_ttl_seconds),
    )
    db.add(replacement)
    db.flush()
    return new_token, new_csrf


def rotate_csrf(row: SessionRow) -> str:
    """数据库只保存摘要；页面每次取防伪令牌时轮换并返回新明文。"""
    csrf = generate_token()
    row.csrf_hash = token_hash(csrf)
    return csrf


def revoke_session(db: Session, row: SessionRow) -> None:
    row.revoked_at = datetime.now(UTC)


def revoke_user_sessions(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(SessionRow)
        .where(
            SessionRow.user_id == user_id,
            SessionRow.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(UTC))
    )


def session_user(db: Session, row: SessionRow) -> User | None:
    if row.kind != "authenticated" or row.user_id is None:
        return None
    user = db.get(User, row.user_id)
    if user is None or user.status != "active":
        return None
    return user
