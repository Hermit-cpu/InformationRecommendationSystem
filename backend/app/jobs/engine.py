"""持久任务引擎：短事务领取、租约、状态机与幂等创建。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Callable

from sqlalchemy import select, update
from sqlalchemy.orm import Session as DbSession

from ..api.problems import ProblemError
from ..config import get_settings
from ..models.jobs import Job, JobAttempt

TERMINAL_STATES = {"succeeded", "failed", "cancelled", "uncertain"}


def utcnow() -> datetime:
    return datetime.now(UTC)


def create_job(
    db: DbSession,
    *,
    kind: str,
    access_scope: str,
    owner_user_id: uuid.UUID | None = None,
    requested_by: uuid.UUID | None = None,
    payload: dict[str, Any] | None = None,
) -> Job:
    if access_scope == "private" and owner_user_id is None:
        raise ValueError("private 任务必须有 owner")
    job = Job(
        kind=kind,
        access_scope=access_scope,
        owner_user_id=owner_user_id,
        requested_by=requested_by,
        payload=payload or {},
        state="queued",
    )
    db.add(job)
    db.flush()
    return job


def claim_next_job(db: DbSession) -> tuple[Job, uuid.UUID] | None:
    """领取一个到期任务。使用 FOR UPDATE SKIP LOCKED，领取后立即提交，
    不在执行期间持有数据库锁。租约过期的 running 任务会被重新领取。"""
    now = utcnow()
    rows = db.execute(
        select(Job)
        .where(
            (
                (Job.state == "queued") & (Job.run_after <= now)
            )
            | (
                (Job.state == "retry_wait") & (Job.run_after <= now)
            )
            | (
                (Job.state == "running")
                & (Job.lease_until.is_not(None))
                & (Job.lease_until < now)
            ),
            Job.cancel_requested_at.is_(None),
        )
        .order_by(Job.run_after, Job.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    ).scalars().all()
    if not rows:
        return None
    job = rows[0]
    settings = get_settings()
    lease_token = uuid.uuid4()
    job.state = "running"
    job.lease_until = now + timedelta(seconds=settings.job_lease_seconds)
    job.lease_token = lease_token
    job.attempt_no += 1
    attempt = JobAttempt(
        job_id=job.id,
        attempt_no=job.attempt_no,
        state="started",
        dispatch_phase="claimed",
    )
    db.add(attempt)
    db.commit()
    return job, lease_token


def finish_job(
    db: DbSession,
    job_id: uuid.UUID,
    lease_token: uuid.UUID,
    *,
    state: str,
    result_ref: dict[str, Any] | None = None,
    error_code: str | None = None,
    progress: dict[str, Any] | None = None,
    sanitized_detail: dict[str, Any] | None = None,
) -> Job:
    """任务持有人以租约令牌原子收尾；失联的旧 worker 不能覆盖新结果。"""
    job = db.get(Job, job_id)
    if job is None:
        raise ProblemError(404, "JOB_NOT_FOUND", "任务不存在。")
    if job.lease_token != lease_token:
        raise ProblemError(409, "JOB_LEASE_LOST", "任务租约已失效，无法更新。")
    if job.state in TERMINAL_STATES:
        return job
    job.state = state
    if result_ref is not None:
        job.result_ref = result_ref
    if error_code is not None:
        job.error_code = error_code
    if progress is not None:
        job.progress = progress
    attempt = db.execute(
        select(JobAttempt).where(
            JobAttempt.job_id == job.id,
            JobAttempt.attempt_no == job.attempt_no,
        )
    ).scalar_one_or_none()
    if attempt is not None:
        attempt.state = state
        attempt.finished_at = utcnow()
        if error_code is not None:
            attempt.error_code = error_code
        if sanitized_detail:
            attempt.sanitized_detail = sanitized_detail
    db.commit()
    return job


def schedule_retry(
    db: DbSession,
    job_id: uuid.UUID,
    lease_token: uuid.UUID,
    *,
    error_code: str,
    sanitized_detail: dict[str, Any] | None = None,
) -> Job:
    """可安全重试的失败：退避后回到队列；超过最大次数则失败。"""
    job = db.get(Job, job_id)
    if job is None:
        raise ProblemError(404, "JOB_NOT_FOUND", "任务不存在。")
    if job.lease_token != lease_token:
        raise ProblemError(409, "JOB_LEASE_LOST", "任务租约已失效。")
    if job.state in TERMINAL_STATES:
        return job
    settings = get_settings()
    if job.attempt_no >= settings.job_max_attempts:
        return finish_job(
            db,
            job.id,
            lease_token,
            state="failed",
            error_code=error_code,
            sanitized_detail=sanitized_detail,
        )
    job.state = "retry_wait"
    job.error_code = error_code
    job.lease_token = None
    job.lease_until = None
    backoff = min(2 ** job.attempt_no, 60)
    job.run_after = utcnow() + timedelta(seconds=backoff)
    attempt = db.execute(
        select(JobAttempt).where(
            JobAttempt.job_id == job.id,
            JobAttempt.attempt_no == job.attempt_no,
        )
    ).scalar_one_or_none()
    if attempt is not None:
        attempt.state = "retry_wait"
        attempt.finished_at = utcnow()
        attempt.error_code = error_code
        if sanitized_detail:
            attempt.sanitized_detail = sanitized_detail
    db.commit()
    return job


def request_cancel(db: DbSession, job: Job) -> Job:
    """记录取消意图。排队中的任务立即取消；已发送外部的请求不承诺停止。"""
    if job.state == "queued":
        job.state = "cancelled"
        job.cancel_requested_at = utcnow()
    elif job.state in ("running", "retry_wait", "cancel_requested"):
        job.cancel_requested_at = utcnow()
        if job.state != "cancel_requested":
            job.state = "cancel_requested"
    db.commit()
    return job


def create_retry_job(
    db: DbSession, original: Job, *, requested_by: uuid.UUID
) -> Job:
    """手动重试创建新任务并关联原任务，不覆盖旧尝试。"""
    if original.state not in ("failed", "cancelled", "uncertain"):
        raise ProblemError(
            409, "JOB_NOT_RETRYABLE", "只有失败、取消或结果不确定的任务可以重试。"
        )
    new_job = create_job(
        db,
        kind=original.kind,
        access_scope=original.access_scope,
        owner_user_id=original.owner_user_id,
        requested_by=requested_by,
        payload=original.payload,
    )
    new_job.retry_of_job_id = original.id
    db.flush()
    return new_job


def serialize_job(job: Job) -> dict:
    return {
        "job_id": str(job.id),
        "kind": job.kind,
        "state": job.state,
        "progress": job.progress or {},
        "result_ref": job.result_ref,
        "error_code": job.error_code,
        "retryable": job.state == "failed",
        "created_at": job.created_at.isoformat(),
        "updated_at": job.updated_at.isoformat(),
    }


Handler = Callable[[DbSession, Job], None]
