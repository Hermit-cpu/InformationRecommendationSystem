"""任务引擎：领取租约、取消、重试与幂等键冲突。"""

from __future__ import annotations

import uuid

from .conftest import write_headers
from .test_ingest import drain_worker


def _new_job(db, kind: str = "world_snapshot", **kwargs):
    from app.jobs.engine import create_job

    return create_job(db, kind=kind, access_scope="system", **kwargs)


def test_claim_sets_lease_and_attempt(db_session):
    job = _new_job(db_session)
    db_session.commit()

    from app.jobs.engine import claim_next_job

    claimed = claim_next_job(db_session)
    assert claimed is not None
    claimed_job, lease_token = claimed
    assert claimed_job.id == job.id
    assert claimed_job.state == "running"
    assert claimed_job.attempt_no == 1
    assert claimed_job.lease_token == lease_token

    # 已被领取的任务不会被第二个 worker 重复领取
    again = claim_next_job(db_session)
    assert again is None or again[0].id != job.id


def test_finish_with_wrong_lease_rejected(db_session):
    job = _new_job(db_session)
    db_session.commit()
    from app.jobs.engine import claim_next_job, finish_job
    from app.api.problems import ProblemError

    claimed_job, _lease = claim_next_job(db_session)
    with_quote = uuid.uuid4()  # 伪造的租约令牌
    try:
        finish_job(
            db_session,
            claimed_job.id,
            with_quote,
            state="succeeded",
            result_ref={"x": 1},
        )
    except ProblemError as exc:
        assert exc.status == 409
    else:
        raise AssertionError("失联 worker 不应能覆盖任务结果")


def test_cancel_queued_job_immediately(db_session):
    job = _new_job(db_session)
    db_session.commit()

    from app.jobs.engine import request_cancel

    request_cancel(db_session, job)
    assert job.state == "cancelled"


def test_retry_creates_new_linked_job(db_session):
    job = _new_job(db_session)
    db_session.commit()
    from app.jobs.engine import claim_next_job, finish_job

    claimed_job, lease = claim_next_job(db_session)
    finish_job(db_session, claimed_job.id, lease, state="failed", error_code="X")

    from app.jobs.engine import create_retry_job

    new_job = create_retry_job(db_session, job, requested_by=job.requested_by)
    db_session.commit()
    assert new_job.id != job.id
    assert new_job.retry_of_job_id == job.id
    assert new_job.state == "queued"


def test_ingest_idempotency_conflict(admin_client):
    source = admin_client.post(
        "/api/v1/admin/sources",
        json={
            "name": "Idem Wire",
            "feed_url": "https://idem.test/rss",
            "schedule": "",
            "rights_policy": "metadata_only",
        },
        headers=write_headers(admin_client),
    ).json()

    first = admin_client.post(
        f"/api/v1/admin/sources/{source['id']}/ingest-jobs",
        json={},
        headers=write_headers(admin_client, "idem-key-1"),
    )
    assert first.status_code == 202

    # 同键同请求：返回原任务
    replay = admin_client.post(
        f"/api/v1/admin/sources/{source['id']}/ingest-jobs",
        json={},
        headers=write_headers(admin_client, "idem-key-1"),
    )
    assert replay.status_code == 202
    assert replay.json()["job_id"] == first.json()["job_id"]

    # 取消排队任务后才能再次采集
    cancelled = admin_client.post(
        f"/api/v1/admin/jobs/{first.json()['job_id']}/cancellations",
        json={},
        headers=write_headers(admin_client, "cancel-key-1"),
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["state"] == "cancelled"

    retried = admin_client.post(
        f"/api/v1/admin/jobs/{first.json()['job_id']}/retries",
        json={},
        headers=write_headers(admin_client, "retry-key-1"),
    )
    assert retried.status_code == 200
    assert retried.json()["job_id"] != first.json()["job_id"]


def test_private_job_not_visible_to_other_user(
    reader_client, client, admin_client, monkeypatch
):
    from .test_feeds import seed  # 复用造数

    seed(admin_client, monkeypatch)
    accepted = reader_client.post(
        "/api/v1/me/recommendation-snapshots",
        json={},
        headers=write_headers(reader_client, "private-job-1"),
    ).json()

    own = reader_client.get(f"/api/v1/me/jobs/{accepted['job_id']}")
    assert own.status_code == 200

    from .conftest import bootstrap_account, login

    bootstrap_account("intruder-reader", "reader-password-1")
    login(client, "intruder-reader", "reader-password-1")
    other = client.get(f"/api/v1/me/jobs/{accepted['job_id']}")
    assert other.status_code == 404, "他人私有任务不可见且不泄露存在性"
