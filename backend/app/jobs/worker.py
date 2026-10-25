"""后台 worker：领取持久任务并分发给处理器。

运行入口：python -m app.jobs.worker [--once]
开发便捷：INFOSYS_DEV_INLINE_WORKER=1 时随 API 进程启动一个线程。
"""

from __future__ import annotations

import argparse
import logging
import threading
import time

from sqlalchemy import select, update
from sqlalchemy.orm import Session as DbSession

from ..config import get_settings
from ..db import SessionLocal
from ..models.jobs import Job
from . import engine

logger = logging.getLogger("infosys.worker")


def _handlers() -> dict:
    from ..feedgen.personal import generate_personal_snapshot
    from ..feedgen.world import generate_world_snapshot
    from ..ai.service import execute_ai_job
    from ..ingest.fulltext import run_fulltext_job
    from ..ingest.service import run_ingest_job
    from ..translate.service import translate_version

    return {
        "source_ingest": run_ingest_job,
        "world_snapshot": generate_world_snapshot,
        "personal_snapshot": generate_personal_snapshot,
        "translate_version": translate_version,
        "article_fulltext": run_fulltext_job,
        "ai_run": execute_ai_job,
    }


def _execute(db: DbSession, job: Job, lease_token) -> None:
    handlers = _handlers()
    handler = handlers.get(job.kind)
    if handler is None:
        engine.finish_job(
            db,
            job.id,
            lease_token,
            state="failed",
            error_code="UNKNOWN_JOB_KIND",
            sanitized_detail={"kind": job.kind},
        )
        return
    try:
        result = handler(db, job)
    except Exception as exc:  # 处理器未捕获的异常按可重试失败处理
        logger.exception("job %s handler crashed", job.id)
        engine.schedule_retry(
            db,
            job.id,
            lease_token,
            error_code="HANDLER_CRASH",
            sanitized_detail={"reason": str(exc)[:200]},
        )
        return
    state = result.get("state", "failed")
    if state == "retry":
        engine.schedule_retry(
            db,
            job.id,
            lease_token,
            error_code=result.get("error_code", "RETRYABLE_FAILURE"),
            sanitized_detail=result.get("sanitized_detail"),
        )
        return
    if state not in ("succeeded", "failed", "uncertain", "cancelled"):
        state = "failed"
    engine.finish_job(
        db,
        job.id,
        lease_token,
        state=state,
        result_ref=result.get("result_ref"),
        error_code=result.get("error_code"),
        sanitized_detail=result.get("sanitized_detail"),
    )


def _reap_abandoned(db: DbSession) -> None:
    """租约过期且处于取消等待的任务直接置为取消（worker 已失联）。"""
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    db.execute(
        update(Job)
        .where(
            Job.state == "cancel_requested",
            Job.lease_until.is_not(None),
            Job.lease_until < now,
        )
        .values(state="cancelled")
    )
    db.commit()


def run_once(db: DbSession | None = None) -> int:
    """处理一个任务；返回处理的任务数（0 或 1）。测试可直接注入会话。"""
    own_session = db is None
    session = db or SessionLocal()
    try:
        _reap_abandoned(session)
        claimed = engine.claim_next_job(session)
        if claimed is None:
            return 0
        job, lease_token = claimed
        _execute(session, job, lease_token)
        return 1
    finally:
        if own_session:
            session.close()


def run_worker(stop_event: threading.Event | None = None) -> None:
    from ..ai.service import expire_ai
    from ..db import SessionLocal
    from .scheduler import run_scheduler_once

    settings = get_settings()
    logger.info("worker started")
    last_schedule_check = 0.0
    while True:
        if stop_event is not None and stop_event.is_set():
            break
        try:
            if time.monotonic() - last_schedule_check >= 60:
                run_scheduler_once()
                db = SessionLocal()
                try:
                    expire_ai(db)
                finally:
                    db.close()
                last_schedule_check = time.monotonic()
            processed = run_once()
        except Exception:
            logger.exception("worker loop iteration failed")
            processed = 0
        if processed == 0:
            time.sleep(settings.job_poll_interval_seconds)


class InlineWorker:
    """开发模式内嵌 worker 线程；生产使用独立进程运行。"""

    def __init__(self) -> None:
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=run_worker, args=(self._stop,), daemon=True, name="inline-worker"
        )

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()


def main() -> None:
    parser = argparse.ArgumentParser(description="infosys 后台任务 worker")
    parser.add_argument("--once", action="store_true", help="处理一个任务后退出")
    args = parser.parse_args()
    logging.basicConfig(level=get_settings().log_level)
    if args.once:
        run_once()
        return
    run_worker()


if __name__ == "__main__":
    main()
