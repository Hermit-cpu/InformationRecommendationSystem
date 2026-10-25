"""登录失败限流：按账号和来源 IP 的散列键持久记录，不能靠换 cookie 绕过。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..api.problems import ProblemError
from ..config import get_settings
from ..models.account import LoginThrottle
from .security import hmac_sha256


def _key(scope: str, value: str) -> str:
    secret = get_settings().session_secret
    return hmac_sha256(secret, f"{scope}:{value}").hexdigest()


def _lock(db: Session, scope: str, value: str) -> None:
    digest = hmac_sha256(
        get_settings().session_secret, f"throttle:{scope}:{value}"
    ).digest()[:8]
    db.execute(
        text("SELECT pg_advisory_xact_lock(:key)"),
        {"key": int.from_bytes(digest, "big", signed=True)},
    )


def _load(db: Session, scope: str, value: str) -> LoginThrottle | None:
    return db.execute(
        select(LoginThrottle)
        .where(
            LoginThrottle.scope == scope,
            LoginThrottle.key_hash == _key(scope, value),
        )
        .with_for_update()
    ).scalar_one_or_none()


def ensure_allowed(
    db: Session, *, account: str, client_ip: str, now: datetime | None = None
) -> None:
    now = now or datetime.now(UTC)
    for scope, value in (("account", account.lower()), ("ip", client_ip)):
        row = _load(db, scope, value)
        if row is None or row.blocked_until is None:
            continue
        if row.blocked_until > now:
            retry_after = max(
                1, int((row.blocked_until - now).total_seconds())
            )
            raise ProblemError(
                429,
                "TOO_MANY_ATTEMPTS",
                "尝试次数过多，请稍后再试。",
                headers={"retry-after": str(retry_after)},
            )


def record_failure(
    db: Session,
    *,
    account: str,
    client_ip: str,
    now: datetime | None = None,
) -> None:
    settings = get_settings()
    now = now or datetime.now(UTC)
    window = timedelta(seconds=settings.login_rate_limit_window_seconds)
    limits = {
        "account": settings.login_rate_limit_attempts,
        "ip": settings.login_rate_limit_ip_attempts,
    }
    for scope, value in (("account", account.lower()), ("ip", client_ip)):
        _lock(db, scope, value)
        row = _load(db, scope, value)
        if row is None:
            row = LoginThrottle(
                scope=scope,
                key_hash=_key(scope, value),
                failed_count=0,
                window_started_at=now,
            )
            db.add(row)
        elif now - row.window_started_at > window:
            row.failed_count = 0
            row.window_started_at = now
            row.blocked_until = None
        row.failed_count += 1
        row.updated_at = now
        if row.failed_count >= limits[scope]:
            row.blocked_until = now + window


def clear_account_failures(db: Session, account: str) -> None:
    row = _load(db, "account", account.lower())
    if row is not None:
        db.delete(row)
