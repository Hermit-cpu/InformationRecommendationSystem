"""管理端：系统任务、账号管理、审计与清理预览。"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from ...core.idempotency import (
    canonical_request_hash,
    ensure_same_request,
    find_or_prepare,
    record_idempotency,
    require_key,
)
from ...core.security import hash_password, sha256_hex
from ...core.sessions import revoke_user_sessions
from ...db import get_db
from ...jobs import engine
from ...models.account import User
from ...models.feed import FeedSnapshot
from ...models.jobs import AuditEvent, Job, JobAttempt
from ..deps import require_admin
from ..etag import current_revision_from_if_match
from ..etag_builders import account_etag
from ..problems import ProblemError
from .admin_common import admin_router, audit_event, serialize_admin_job

router = admin_router()


@router.get("/admin/jobs")
def admin_jobs(
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    jobs = (
        db.execute(
            select(Job)
            .where(Job.access_scope == "system")
            .order_by(Job.created_at.desc())
            .limit(100)
        )
        .scalars()
        .all()
    )
    return [serialize_admin_job(job) for job in jobs]


def _system_job(db: DbSession, job_id: uuid.UUID) -> Job:
    job = db.get(Job, job_id)
    if job is None or job.access_scope != "system":
        raise ProblemError(404, "JOB_NOT_FOUND", "任务不存在。")
    return job


@router.get("/admin/jobs/{job_id}")
def admin_job_detail(
    job_id: uuid.UUID,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    job = _system_job(db, job_id)
    attempts = (
        db.execute(
            select(JobAttempt)
            .where(JobAttempt.job_id == job.id)
            .order_by(JobAttempt.attempt_no)
        )
        .scalars()
        .all()
    )
    body = serialize_admin_job(job)
    body["attempts"] = [
        {
            "attempt_no": attempt.attempt_no,
            "state": attempt.state,
            "error_code": attempt.error_code,
            "sanitized_detail": attempt.sanitized_detail or {},
            "started_at": attempt.started_at.isoformat()
            if attempt.started_at
            else None,
            "finished_at": attempt.finished_at.isoformat()
            if attempt.finished_at
            else None,
        }
        for attempt in attempts
    ]
    return body


@router.post("/admin/jobs/{job_id}/cancellations")
def admin_cancel_job(
    job_id: uuid.UUID,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    key = require_key(request)
    request_hash = canonical_request_hash(request)
    existing = find_or_prepare(
        db,
        user_id=admin.id,
        operation="admin_job_cancellation",
        key=key,
        request_hash=request_hash,
    )
    if existing is not None:
        ensure_same_request(existing, request_hash)
        job = db.get(Job, existing.resource_id)
        if job is not None:
            return serialize_admin_job(job)
    job = _system_job(db, job_id)
    engine.request_cancel(db, job)
    audit_event(
        db, admin, "job.cancel_requested", "job", str(job.id),
        {"state": job.state}, request,
    )
    record_idempotency(
        db,
        user_id=admin.id,
        operation="admin_job_cancellation",
        key=key,
        request_hash=request_hash,
        resource_type="job",
        resource_id=job.id,
    )
    db.commit()
    return serialize_admin_job(job)


@router.post("/admin/jobs/{job_id}/retries")
def admin_retry_job(
    job_id: uuid.UUID,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    key = require_key(request)
    request_hash = canonical_request_hash(request)
    existing = find_or_prepare(
        db,
        user_id=admin.id,
        operation="admin_job_retry",
        key=key,
        request_hash=request_hash,
    )
    if existing is not None:
        ensure_same_request(existing, request_hash)
        job = db.get(Job, existing.resource_id)
        if job is not None:
            return serialize_admin_job(job)
    job = _system_job(db, job_id)
    new_job = engine.create_retry_job(db, job, requested_by=admin.id)
    audit_event(
        db, admin, "job.retry_created", "job", str(new_job.id),
        {"retry_of_job_id": str(job.id), "kind": job.kind}, request,
    )
    record_idempotency(
        db,
        user_id=admin.id,
        operation="admin_job_retry",
        key=key,
        request_hash=request_hash,
        resource_type="job",
        resource_id=new_job.id,
    )
    db.commit()
    return serialize_admin_job(new_job)


def _serialize_account(user: User) -> dict:
    return {
        "id": str(user.id),
        "username": user.username,
        "display_name": user.display_name,
        "roles": [user.role],
        "status": user.status,
        "must_change_password": user.must_change_password,
        "revision": user.revision,
        "etag": account_etag(user),
    }


@router.get("/admin/users")
def list_users(
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    users = (
        db.execute(
            select(User)
            .where(User.id.is_not(None))
            .order_by(User.created_at)
        )
        .scalars()
        .all()
    )
    return [_serialize_account(user) for user in users]


class AccountInput(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    display_name: str = Field(min_length=1, max_length=80)
    role: str
    initial_password: str = Field(min_length=8, max_length=256)


@router.post("/admin/users", status_code=201)
def create_account(
    body: AccountInput,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    if re.fullmatch(r"[A-Za-z0-9._-]{3,64}", body.username) is None:
        raise ProblemError(
            422,
            "USERNAME_INVALID",
            "用户名须为 3—64 位字母/数字/点/下划线/连字符。",
        )
    if body.role not in ("reader", "admin"):
        raise ProblemError(422, "ROLE_INVALID", "角色只支持 reader/admin。")
    username_key = str(body.username).strip().lower()
    existing = db.execute(
        select(User).where(User.username_key == username_key)
    ).scalar_one_or_none()
    if existing is not None:
        raise ProblemError(409, "USERNAME_EXISTS", "用户名已存在。")
    user = User(
        username=str(body.username).strip(),
        username_key=username_key,
        display_name=str(body.display_name).strip(),
        password_hash=hash_password(body.initial_password),
        role=body.role,
        must_change_password=True,
    )
    db.add(user)
    db.flush()
    audit_event(
        db, admin, "user.created", "user", username_key,
        {"role": body.role}, request,
    )
    db.commit()
    return _serialize_account(user)


class AccountPatch(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    role: str | None = None
    status: str | None = None


def _ensure_not_last_admin(
    db: DbSession, user: User, *, new_role: str | None = None,
    new_status: str | None = None,
) -> None:
    demotes = user.role == "admin" and (
        (new_role is not None and new_role != "admin")
        or (new_status is not None and new_status != "active")
    )
    if not demotes:
        return
    active_admins = db.scalar(
        select(func.count(User.id)).where(
            User.role == "admin", User.status == "active"
        )
    )
    if active_admins <= 1:
        raise ProblemError(
            409, "LAST_ADMIN_PROTECTED", "不能停用或降级最后一个可用管理员。"
        )


@router.patch("/admin/users/{user_id}")
def patch_account(
    user_id: uuid.UUID,
    body: AccountPatch,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    user = db.get(User, user_id)
    if user is None:
        raise ProblemError(404, "USER_NOT_FOUND", "账号不存在。")
    current_revision_from_if_match(request, user.revision, "user", str(user.id))
    changes: dict = {}
    if body.role is not None and body.role != user.role:
        if body.role not in ("reader", "admin"):
            raise ProblemError(422, "ROLE_INVALID", "角色只支持 reader/admin。")
        _ensure_not_last_admin(db, user, new_role=body.role)
        user.role = body.role
        changes["role"] = body.role
    if body.status is not None and body.status != user.status:
        if body.status not in ("active", "disabled"):
            raise ProblemError(422, "STATUS_INVALID", "状态只支持 active/disabled。")
        _ensure_not_last_admin(db, user, new_status=body.status)
        user.status = body.status
        changes["status"] = body.status
        if body.status == "disabled":
            revoke_user_sessions(db, user.id)
    if body.display_name is not None:
        user.display_name = str(body.display_name).strip()
        changes["display_name"] = user.display_name
    user.revision += 1
    audit_event(db, admin, "user.updated", "user", str(user.id), changes, request)
    db.commit()
    return _serialize_account(user)


class PasswordResetInput(BaseModel):
    new_password: str = Field(min_length=8, max_length=256)


@router.post("/admin/users/{user_id}/password-resets")
def reset_password(
    user_id: uuid.UUID,
    body: PasswordResetInput,
    request: Request,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    key = require_key(request)
    request_hash = canonical_request_hash(request)
    user = db.get(User, user_id)
    if user is None:
        raise ProblemError(404, "USER_NOT_FOUND", "账号不存在。")
    existing = find_or_prepare(
        db,
        user_id=admin.id,
        operation="password_reset",
        key=key,
        request_hash=request_hash,
    )
    if existing is not None:
        ensure_same_request(existing, request_hash)
        return {
            "message": "该幂等键已处理过一次密码重置；本次未再次修改密码。"
        }
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = True
    user.revision += 1
    revoke_user_sessions(db, user.id)
    audit_event(db, admin, "user.password_reset", "user", str(user.id), {}, request)
    record_idempotency(
        db,
        user_id=admin.id,
        operation="password_reset",
        key=key,
        request_hash=request_hash,
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()
    return {
        "message": f"已重置 {user.username} 的密码并撤销其全部会话；临时密码不回显，请通过安全渠道转交。"
    }


@router.get("/admin/audit-events")
def list_audit_events(
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    rows = (
        db.execute(
            select(AuditEvent, User)
            .join(User, AuditEvent.actor_id == User.id, isouter=True)
            .where(AuditEvent.id.is_not(None))
            .order_by(AuditEvent.occurred_at.desc())
            .limit(100)
        )
        .all()
    )
    return [
        {
            "id": str(event.id),
            "actor": actor.username if actor else "system",
            "action": event.action,
            "object_type": event.target_type,
            "summary": str(event.safe_changes or {}),
            "created_at": event.occurred_at.isoformat(),
        }
        for event, actor in rows
    ]


class CleanupPreviewInput(BaseModel):
    scope: str


@router.post("/admin/cleanup-previews")
def cleanup_preview(
    body: CleanupPreviewInput,
    admin: User = Depends(require_admin),
    db: DbSession = Depends(get_db),
):
    now = datetime.now(UTC)
    if body.scope == "old_snapshots":
        expired = db.scalar(
            select(func.count(FeedSnapshot.id)).where(
                FeedSnapshot.expires_at.is_not(None),
                FeedSnapshot.expires_at <= now,
            )
        )
        counts = {"expired_snapshots": expired}
        warnings = ["执行前会再次核对引用与依赖；过期快照删除后旧游标失效。"]
    elif body.scope in (
        "expired_ai_results",
        "stale_temp_files",
        "failed_experiment_artifacts",
    ):
        counts = {}
        warnings = ["该范围当前没有可清理对象；AI 清理依赖阶段6实现。"]
    else:
        raise ProblemError(422, "SCOPE_INVALID", "不支持的清理范围。")
    digest_input = ",".join([body.scope, str(sorted(counts.items()))])
    return {
        "preview_id": str(uuid.uuid4()),
        "scope": body.scope,
        "affected_counts": counts,
        "retained_counts": {},
        "warnings": warnings,
        "plan_digest": sha256_hex(digest_input)[:32],
        "generated_at": now.isoformat(),
    }
