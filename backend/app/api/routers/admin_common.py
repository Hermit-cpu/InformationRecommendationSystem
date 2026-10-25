"""管理端公共助手：路由工厂、审计、任务与批次序列化。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ...models.account import User
from ...models.ingest import IngestBatch
from ...models.jobs import AuditEvent, Job
from ..deps import require_admin, session_context, write_guard
from ...models.catalog import Source


def admin_router() -> APIRouter:
    return APIRouter(
        dependencies=[
            Depends(session_context),
            Depends(write_guard),
            Depends(require_admin),
        ],
    )


def audit_event(
    db: DbSession,
    actor: User,
    action: str,
    target_type: str,
    target_id: str,
    safe_changes: dict | None = None,
    request: Request | None = None,
) -> None:
    db.add(
        AuditEvent(
            actor_id=actor.id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            request_id=(
                getattr(request.state, "request_id", "") if request else ""
            ),
            safe_changes=safe_changes or {},
        )
    )


def serialize_admin_job(job: Job) -> dict:
    kind_names = {
        "source_ingest": "ingest",
        "world_snapshot": "world_refresh",
        "feature_build": "feature_build",
        "experiment": "experiment",
        "ai_validation": "ai_validation",
    }
    progress = (job.progress or {}).get("percent")
    return {
        "job_id": str(job.id),
        "kind": kind_names.get(job.kind, job.kind),
        "state": job.state,
        "progress": progress if isinstance(progress, (int, float)) else None,
        "error_code": job.error_code,
        "retryable": job.state == "failed",
        "created_at": job.created_at.isoformat(),
        "updated_at": job.updated_at.isoformat(),
    }


def recent_batches(
    db: DbSession,
    limit: int = 10,
    *,
    source_id=None,
    state: str | None = None,
) -> list[dict]:
    conditions = [IngestBatch.id.is_not(None)]
    if source_id is not None:
        conditions.append(IngestBatch.source_id == source_id)
    if state:
        conditions.append(Job.state == state)
    rows = (
        db.execute(
            select(IngestBatch, Source, Job)
            .join(Source, IngestBatch.source_id == Source.id)
            .join(Job, IngestBatch.job_id == Job.id)
            .where(*conditions)
            .order_by(IngestBatch.started_at.desc())
            .limit(limit)
        )
        .all()
    )
    items = []
    for batch, source, job in rows:
        counts = batch.counts or {}
        items.append(
            {
                "id": str(batch.id),
                "job_id": str(job.id),
                "source_id": str(source.id),
                "source_name": source.name,
                "state": job.state,
                "processed_count": int(counts.get("parsed", 0)),
                "inserted_count": int(counts.get("created", 0)),
                "duplicate_count": int(counts.get("duplicate", 0)),
                "rejected_count": int(counts.get("rejected", 0)),
                "started_at": batch.started_at.isoformat() if batch.started_at else None,
                "finished_at": batch.finished_at.isoformat() if batch.finished_at else None,
                "error_code": job.error_code,
            }
        )
    return items
