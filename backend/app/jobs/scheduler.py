"""来源 cron 调度：由 worker 周期检查，创建持久采集任务。"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from croniter import croniter
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..db import SessionLocal
from ..models.catalog import Source
from ..models.jobs import Job
from .engine import create_job

logger = logging.getLogger("infosys.scheduler")

SCHEDULER_LOCK_KEY = 741_238_901


def valid_cron(expression: str) -> bool:
    return bool(expression.strip()) and croniter.is_valid(expression.strip())


def _due(expression: str, last_ingest_at, now: datetime) -> bool:
    if not valid_cron(expression):
        return False
    if last_ingest_at is None:
        return True
    if last_ingest_at.tzinfo is None:
        last_ingest_at = last_ingest_at.replace(tzinfo=UTC)
    try:
        return croniter(expression.strip(), last_ingest_at).get_next(datetime) <= now
    except (ValueError, OverflowError):
        return False


def enqueue_due_sources(db: Session, now: datetime | None = None) -> int:
    """单个调度器实例执行；数据库 advisory lock 防止多 worker 重复排队。"""
    now = now or datetime.now(UTC)
    locked = db.scalar(
        text("SELECT pg_try_advisory_xact_lock(:key)"),
        {"key": SCHEDULER_LOCK_KEY},
    )
    if not locked:
        return 0
    pending = db.execute(
        select(Job).where(
            Job.kind == "source_ingest",
            Job.state.in_(("queued", "running", "retry_wait")),
        )
    ).scalars().all()
    pending_sources = {
        (job.payload or {}).get("source_id") for job in pending
    }
    created = 0
    for source in db.execute(
        select(Source).where(Source.enabled.is_(True))
    ).scalars():
        expression = (source.schedule or {}).get("expression", "")
        if str(source.id) in pending_sources:
            continue
        if not _due(expression, source.last_ingest_at, now):
            continue
        create_job(
            db,
            kind="source_ingest",
            access_scope="system",
            payload={"source_id": str(source.id)},
        )
        created += 1
    db.commit()
    if created:
        logger.info("scheduled %s ingest jobs", created)
    return created


def run_scheduler_once() -> int:
    db = SessionLocal()
    try:
        return enqueue_due_sources(db)
    finally:
        db.close()
