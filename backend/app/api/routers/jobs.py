"""个人任务查询、取消与重试。"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ...core.idempotency import (
    canonical_request_hash,
    ensure_same_request,
    find_or_prepare,
    record_idempotency,
    require_key,
)
from ...db import get_db
from ...jobs import engine
from ...models.account import User
from ...models.jobs import Job
from ..deps import current_user, session_context, write_guard
from ..problems import ProblemError

router = APIRouter(
    prefix="/me/jobs",
    tags=["jobs"],
    dependencies=[Depends(session_context), Depends(write_guard)],
)


def _own_job(db: DbSession, user: User, job_id: uuid.UUID) -> Job:
    job = db.get(Job, job_id)
    # 私有任务仅本人可见；不区分“不存在”与“不是本人的”，避免越权探测。
    if job is None or job.access_scope != "private" or job.owner_user_id != user.id:
        raise ProblemError(404, "JOB_NOT_FOUND", "任务不存在。")
    return job


@router.get("")
def list_jobs(
    kind: str | None = None,
    state: str | None = None,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    conditions = [
        Job.access_scope == "private",
        Job.owner_user_id == user.id,
    ]
    if kind:
        conditions.append(Job.kind == kind)
    if state:
        conditions.append(Job.state == state)
    jobs = (
        db.execute(
            select(Job)
            .where(*conditions)
            .order_by(Job.created_at.desc())
            .limit(50)
        )
        .scalars()
        .all()
    )
    return [engine.serialize_job(job) for job in jobs]


@router.get("/{job_id}")
def get_job(
    job_id: uuid.UUID,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    return engine.serialize_job(_own_job(db, user, job_id))


@router.post("/{job_id}/cancellations")
def cancel_job(
    job_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    key = require_key(request)
    request_hash = canonical_request_hash(request)
    existing = find_or_prepare(
        db,
        user_id=user.id,
        operation="job_cancellation",
        key=key,
        request_hash=request_hash,
    )
    if existing is not None:
        ensure_same_request(existing, request_hash)
        job = db.get(Job, existing.resource_id)
        if job is not None:
            return engine.serialize_job(job)
    job = _own_job(db, user, job_id)
    engine.request_cancel(db, job)
    record_idempotency(
        db,
        user_id=user.id,
        operation="job_cancellation",
        key=key,
        request_hash=request_hash,
        resource_type="job",
        resource_id=job.id,
    )
    db.commit()
    return engine.serialize_job(job)


@router.post("/{job_id}/retries")
def retry_job(
    job_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    key = require_key(request)
    request_hash = canonical_request_hash(request)
    existing = find_or_prepare(
        db,
        user_id=user.id,
        operation="job_retry",
        key=key,
        request_hash=request_hash,
    )
    if existing is not None:
        ensure_same_request(existing, request_hash)
        job = db.get(Job, existing.resource_id)
        if job is not None:
            return engine.serialize_job(job)
    job = _own_job(db, user, job_id)
    new_job = engine.create_retry_job(db, job, requested_by=user.id)
    record_idempotency(
        db,
        user_id=user.id,
        operation="job_retry",
        key=key,
        request_hash=request_hash,
        resource_type="job",
        resource_id=new_job.id,
    )
    db.commit()
    return engine.serialize_job(new_job)
