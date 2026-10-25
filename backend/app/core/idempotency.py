"""幂等键处理：同键同请求返回原资源，同键不同请求拒绝。"""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import Request
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models.jobs import IdempotencyRecord
from ..api.problems import ProblemError
from .security import sha256_hex


def canonical_request_hash(request: Request, body: bytes | None = None) -> str:
    parts = [
        request.method,
        request.url.path,
        request.headers.get("idempotency-key", ""),
        (body or b"").decode("utf-8", errors="replace"),
    ]
    return sha256_hex("\n".join(parts))


def find_or_prepare(
    db: Session,
    *,
    user_id: uuid.UUID | None,
    operation: str,
    key: str,
    request_hash: str,
) -> IdempotencyRecord | None:
    """存在未过期记录时返回它（调用方校验 request_hash）；否则清理过期项后返回 None。"""
    # 同一用户+操作+键在事务内串行，避免两个并发请求都看不到记录后各做一次。
    lock_source = f"{user_id}|{operation}|{key}".encode("utf-8")
    lock_key = int.from_bytes(
        hashlib.sha256(lock_source).digest()[:8], "big", signed=True
    )
    db.execute(
        text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_key}
    )
    record = db.execute(
        select(IdempotencyRecord).where(
            IdempotencyRecord.user_id == user_id,
            IdempotencyRecord.operation == operation,
            IdempotencyRecord.key == key,
        )
    ).scalar_one_or_none()
    now = datetime.now(UTC)
    if record is not None:
        if record.expires_at > now:
            return record
        db.delete(record)
        db.flush()
    # 顺手清理该操作下其他过期记录，避免表无限增长
    db.execute(
        delete(IdempotencyRecord).where(
            IdempotencyRecord.operation == operation,
            IdempotencyRecord.expires_at <= now,
        )
    )
    return None


def ensure_same_request(record: IdempotencyRecord, request_hash: str) -> None:
    if record.request_hash != request_hash:
        raise ProblemError(
            409,
            "IDEMPOTENCY_KEY_REUSED",
            "该幂等键已用于不同的请求内容，请更换键后重试。",
        )


def record_idempotency(
    db: Session,
    *,
    user_id: uuid.UUID | None,
    operation: str,
    key: str,
    request_hash: str,
    resource_type: str,
    resource_id: uuid.UUID,
) -> IdempotencyRecord:
    record = IdempotencyRecord(
        user_id=user_id,
        operation=operation,
        key=key,
        request_hash=request_hash,
        resource_type=resource_type,
        resource_id=resource_id,
        expires_at=datetime.now(UTC)
        + timedelta(hours=get_settings().idempotency_ttl_hours),
    )
    db.add(record)
    db.flush()
    return record


def require_key(request: Request) -> str:
    key = request.headers.get("idempotency-key", "").strip()
    if not key:
        raise ProblemError(
            400, "IDEMPOTENCY_KEY_REQUIRED", "该操作需要 Idempotency-Key 请求头。"
        )
    if len(key) > 128:
        raise ProblemError(422, "IDEMPOTENCY_KEY_INVALID", "幂等键过长。")
    return key
