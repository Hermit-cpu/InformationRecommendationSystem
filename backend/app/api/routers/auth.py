"""登录、会话与密码管理。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ...config import get_settings
from ...core.csrf import verify_csrf, verify_origin
from ...core.security import hash_password, verify_password
from ...core.sessions import (
    clear_session_cookie,
    create_session,
    load_session,
    revoke_session,
    revoke_user_sessions,
    rotate_session,
    session_user,
    set_session_cookie,
)
from ...db import get_db
from ...models.account import SessionRow, User
from ..deps import session_context
from ..problems import ProblemError

router = APIRouter(
    prefix="/auth", tags=["auth"], dependencies=[Depends(session_context)]
)


class LoginInput(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class PasswordChangeInput(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)


def serialize_user(user: User) -> dict:
    return {
        "id": str(user.id),
        "username": user.username,
        "display_name": user.display_name,
        "roles": [user.role],
        "status": user.status,
        "must_change_password": user.must_change_password,
    }


def serialize_session(user: User | None, csrf_token: str | None = None) -> dict:
    body = {
        "authenticated": user is not None,
        "user": serialize_user(user) if user else None,
        "must_change_password": bool(user and user.must_change_password),
    }
    if csrf_token is not None:
        body["csrf_token"] = csrf_token
    return body


@router.get("/csrf")
def issue_csrf(request: Request, response: Response, db: DbSession = Depends(get_db)):
    session = getattr(request.state, "session", None)
    settings = get_settings()
    if session is None:
        session, token, csrf_token = create_session(db, kind="preauth")
        db.commit()
        set_session_cookie(
            response, token, settings.preauth_ttl_seconds
        )
        return {"csrf_token": csrf_token, "expires_in": settings.preauth_ttl_seconds}
    return {
        "csrf_token": session.csrf_token,
        "expires_in": settings.preauth_ttl_seconds,
    }


@router.post("/login")
def login(
    body: LoginInput,
    request: Request,
    response: Response,
    db: DbSession = Depends(get_db),
):
    verify_origin(request)
    session: SessionRow | None = getattr(request.state, "session", None)
    verify_csrf(request, session)
    if session is None:
        raise ProblemError(
            403, "CSRF_INVALID", "请先访问 /auth/csrf 建立防伪会话。"
        )

    settings = get_settings()
    now = datetime.now(UTC)
    if session.failed_window_started_at is not None:
        window_start = session.failed_window_started_at
        if (
            now - window_start
            > timedelta(seconds=settings.login_rate_limit_window_seconds)
        ):
            session.failed_logins = 0
            session.failed_window_started_at = None
    if session.failed_logins >= settings.login_rate_limit_attempts:
        raise ProblemError(
            429,
            "TOO_MANY_ATTEMPTS",
            "尝试次数过多，请稍后再试。",
            headers={"retry-after": str(settings.login_rate_limit_window_seconds)},
        )

    user = db.execute(
        select(User).where(User.username_key == body.username.strip().lower())
    ).scalar_one_or_none()
    ok = user is not None and verify_password(body.password, user.password_hash)
    if not ok:
        session.failed_logins += 1
        if session.failed_window_started_at is None:
            session.failed_window_started_at = now
        db.commit()
        raise ProblemError(401, "INVALID_CREDENTIALS", "用户名或密码不正确。")
    if user.status != "active":
        db.commit()
        raise ProblemError(403, "ACCOUNT_DISABLED", "账号已停用，请联系管理员。")

    session.failed_logins = 0
    session.failed_window_started_at = None
    session.user_id = user.id
    token, csrf_token = rotate_session(db, session)
    db.commit()
    set_session_cookie(response, token, settings.session_ttl_seconds)
    return serialize_session(user, csrf_token)


@router.get("/session")
def whoami(request: Request, db: DbSession = Depends(get_db)):
    session = getattr(request.state, "session", None)
    user = session_user(db, session) if session else None
    return serialize_session(user)


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: DbSession = Depends(get_db),
):
    verify_origin(request)
    session = getattr(request.state, "session", None)
    verify_csrf(request, session)
    if session is not None:
        revoke_session(db, session)
        db.commit()
    clear_session_cookie(response)
    return {"ok": True}


def change_password_route(
    request: Request, response: Response, db: DbSession, body: PasswordChangeInput
):
    """独立函数便于 /me/password 与 /auth 前缀复用。"""
    verify_origin(request)
    session = getattr(request.state, "session", None)
    verify_csrf(request, session)
    user = session_user(db, session) if session else None
    if user is None:
        raise ProblemError(401, "AUTHENTICATION_REQUIRED", "请先登录。")
    if not verify_password(body.current_password, user.password_hash):
        raise ProblemError(403, "INVALID_CREDENTIALS", "当前密码不正确。")
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    user.revision += 1
    revoke_user_sessions(db, user.id)
    db.commit()
    clear_session_cookie(response)
    return {"ok": True}


password_router = APIRouter(
    prefix="/me", tags=["auth"], dependencies=[Depends(session_context)]
)


@password_router.put("/password")
def change_password(
    body: PasswordChangeInput,
    request: Request,
    response: Response,
    db: DbSession = Depends(get_db),
):
    return change_password_route(request, response, db, body)
