"""API 公共依赖：会话上下文、登录与管理员守卫、写请求防护。"""

from __future__ import annotations

import uuid
from collections.abc import Iterator

from fastapi import Depends, Request
from sqlalchemy.orm import Session as DbSession

from ..core.csrf import verify_csrf, verify_origin
from ..core.sessions import load_session, session_user
from ..db import get_db
from ..models.account import SessionRow, User
from .problems import ProblemError


def session_context(
    request: Request, db: DbSession = Depends(get_db)
) -> Iterator[None]:
    request.state.session = load_session(db, request)
    yield


def write_guard(request: Request) -> None:
    verify_origin(request)
    verify_csrf(request, getattr(request.state, "session", None))


def current_user(
    request: Request, db: DbSession = Depends(get_db)
) -> User:
    session: SessionRow | None = getattr(request.state, "session", None)
    if session is None:
        raise ProblemError(401, "AUTHENTICATION_REQUIRED", "请先登录。")
    user = session_user(db, session)
    if user is None:
        raise ProblemError(401, "AUTHENTICATION_REQUIRED", "登录已失效，请重新登录。")
    if user.must_change_password:
        raise ProblemError(
            403,
            "PASSWORD_CHANGE_REQUIRED",
            "首次登录需要先修改临时密码。",
            headers={"x-reason": "password-change-required"},
        )
    request.state.user = user
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise ProblemError(403, "ADMIN_REQUIRED", "该操作需要管理员权限。")
    return user


def user_id_of(user: User) -> uuid.UUID:
    return user.id
