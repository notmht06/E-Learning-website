"""
Tests for Dramatiq + RabbitMQ Queue Architecture, Transactional Outbox,
Idempotency, Exponential Backoff, DLQ transitions, and Endpoint Integration.
"""
import asyncio
import os
import sys
import uuid

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath("."))

from backend.app.core.queue import (
    ALL_QUEUES,
    QUEUE_ANALYTICS_REPORTS,
    QUEUE_DOCUMENTS_INGEST,
    QUEUE_MAINTENANCE,
    QUEUE_NOTIFICATIONS_SMS,
    OutboxPublisher,
    compute_backoff_seconds,
    enqueue_job,
    execute_job_with_tracking,
    get_dlq_name,
    get_registered_tasks,
    register_task_handler,
)
from backend.app.main import app
from backend.app.models.database import async_session, ensure_db_initialized
from backend.app.models.models import BackgroundJob, OutboxEvent
from sqlalchemy import select

client = TestClient(app)


def _login_admin() -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={"phone": "09120000000", "password": "admin_secret_2026"},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_all_eight_queues_and_handlers_registered():
    import backend.app.core.worker  # noqa: F401

    expected = {
        "media.transcode",
        "media.transcribe",
        "documents.ingest",
        "ai.long_tasks",
        "notifications.sms",
        "notifications.email",
        "analytics.reports",
        "maintenance",
    }
    assert set(ALL_QUEUES) == expected
    registered = get_registered_tasks()
    for task_name in (
        "transcode_video_to_hls",
        "transcribe_and_summarize_chapter",
        "ingest_course_handout",
        "run_ai_long_task",
        "dispatch_bulk_sms",
        "dispatch_email_notification",
        "process_order_paid_side_effects",
        "cleanup_expired_sessions",
        "publish_outbox_events_task",
    ):
        assert task_name in registered
    assert get_dlq_name("media.transcode") == "media.transcode.dlq"


def test_backoff_and_validation_errors():
    assert compute_backoff_seconds(1) == 5
    assert compute_backoff_seconds(2) == 10
    assert compute_backoff_seconds(3) == 20
    assert compute_backoff_seconds(20) == 900

    async def _invalid():
        with pytest.raises(ValueError):
            await enqueue_job(None, "unknown.queue", "cleanup_expired_sessions", {})
        with pytest.raises(ValueError):
            await enqueue_job(None, QUEUE_MAINTENANCE, "non_existent_task", {})

    asyncio.run(_invalid())


def test_background_job_idempotency_and_dlq_transition():
    async def _fail_handler(**kwargs):
        raise RuntimeError("simulated worker crash")

    task_name = f"test_fail_{uuid.uuid4().hex[:6]}"
    register_task_handler(task_name, QUEUE_MAINTENANCE, _fail_handler, max_retries=2)
    idem_key = f"idem-{uuid.uuid4().hex[:8]}"

    async def _run():
        await ensure_db_initialized()
        async with async_session() as db:
            j1 = await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name=task_name,
                payload={"x": 1},
                idempotency_key=idem_key,
                max_retries=2,
            )
            await db.commit()
            assert j1["deduplicated"] is False

            j2 = await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name=task_name,
                payload={"x": 1},
                idempotency_key=idem_key,
                max_retries=2,
            )
            assert j2["deduplicated"] is True
            assert j2["job_id"] == j1["job_id"]

            # Attempt 1 -> status='failed' with next_retry_at
            with pytest.raises(RuntimeError):
                await execute_job_with_tracking(j1["job_id"], task_name, {"x": 1})

            res1 = await db.execute(select(BackgroundJob).where(BackgroundJob.id == j1["job_id"]))
            row1 = res1.scalar_one()
            await db.refresh(row1)
            assert row1.status == "failed"
            assert row1.attempts == 1
            assert row1.next_retry_at is not None

            # Attempt 2 (max_retries=2) -> status='dlq'
            with pytest.raises(RuntimeError):
                await execute_job_with_tracking(j1["job_id"], task_name, {"x": 1})

            await db.refresh(row1)
            assert row1.status == "dlq"
            assert row1.attempts == 2
            assert row1.next_retry_at is None
            assert "simulated worker crash" in (row1.last_error or "")

    asyncio.run(_run())


def test_transactional_outbox_record_and_publish():
    order_id = f"ORD-TEST-{uuid.uuid4().hex[:8]}"
    idem = f"order.paid:{order_id}"

    async def _run():
        await ensure_db_initialized()
        async with async_session() as db:
            ev1 = await OutboxPublisher.record_event(
                db=db,
                event_type="order.paid",
                aggregate_type="order",
                aggregate_id=order_id,
                payload={"order_id": order_id, "user_id": None, "amount": 50000},
                idempotency_key=idem,
            )
            ev2 = await OutboxPublisher.record_event(
                db=db,
                event_type="order.paid",
                aggregate_type="order",
                aggregate_id=order_id,
                payload={"order_id": order_id, "user_id": None, "amount": 50000},
                idempotency_key=idem,
            )
            assert ev1.id == ev2.id
            await db.commit()

            pub_res = await OutboxPublisher.publish_pending(db, limit=50)
            assert pub_res["published"] >= 1

            res = await db.execute(select(OutboxEvent).where(OutboxEvent.id == ev1.id))
            refreshed = res.scalar_one()
            assert refreshed.status == "published"
            assert refreshed.published_at is not None

            job_res = await db.execute(
                select(BackgroundJob).where(BackgroundJob.idempotency_key == f"outbox:{idem}")
            )
            job = job_res.scalar_one_or_none()
            assert job is not None
            assert job.queue_name == QUEUE_ANALYTICS_REPORTS

    asyncio.run(_run())


def test_admin_handout_and_jobs_endpoints():
    # Auth required
    assert client.get("/api/v1/admin/jobs").status_code == 401

    admin_tok = _login_admin()
    headers = {"Authorization": f"Bearer {admin_tok}"}

    res = client.post(
        "/api/v1/admin/courses/course-ishraq/handouts",
        json={
            "title": "جزوه تستی صف",
            "raw_text": "حکمت اشراق بر پایه نور و شهود استوار است.",
            "idempotency_key": f"handout-{uuid.uuid4().hex[:8]}",
        },
        headers=headers,
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["success"] is True
    assert data["queued"] is True
    assert data["queue"] == QUEUE_DOCUMENTS_INGEST
    assert data["job_id"]

    job_res = client.get(f"/api/v1/admin/jobs/{data['job_id']}", headers=headers)
    assert job_res.status_code == 200, job_res.text
    assert job_res.json()["queue_name"] == QUEUE_DOCUMENTS_INGEST

    list_res = client.get(f"/api/v1/admin/jobs?queue_name={QUEUE_DOCUMENTS_INGEST}", headers=headers)
    assert list_res.status_code == 200
    assert list_res.json()["count"] >= 1


def test_payment_verify_records_outbox_event_synchronously():
    # Register a fresh student, create free order, init & verify payment
    phone = f"0917{uuid.uuid4().int % 10000000:07d}"
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "دانشجوی پرداخت", "phone": phone, "password": "Password123!"},
    )
    assert reg.status_code == 200, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    ord_res = client.post(
        "/api/v1/orders/create",
        json={"items": [{"item_id": "course-ishraq", "item_type": "course", "title": "حکمت اشراق", "price": 0}]},
        headers=headers,
    )
    assert ord_res.status_code == 200, ord_res.text
    order_id = ord_res.json()["order_id"]

    init_res = client.post(
        "/api/v1/payment/init",
        json={"order_id": order_id, "gateway": "zarinpal", "return_url": "http://localhost:3000/callback"},
        headers=headers,
    )
    assert init_res.status_code == 200, init_res.text
    authority = init_res.json()["payment_token"]

    ver_res = client.post(
        "/api/v1/payment/verify",
        json={"authority": authority, "status": "OK"},
        headers=headers,
    )
    assert ver_res.status_code == 200, ver_res.text
    assert ver_res.json()["success"] is True

    async def _check_outbox():
        async with async_session() as db:
            res = await db.execute(
                select(OutboxEvent).where(OutboxEvent.idempotency_key == f"order.paid:{order_id}")
            )
            ev = res.scalar_one_or_none()
            assert ev is not None
            assert ev.event_type == "order.paid"
            assert ev.aggregate_id == order_id

    asyncio.run(_check_outbox())


def test_post_commit_dispatch_and_rollback_safety(monkeypatch):
    import backend.app.core.queue as queue_mod

    dispatched = []

    def _fake_dispatch(mode, job_id, task_name, payload):
        dispatched.append({"mode": mode, "job_id": job_id, "task_name": task_name, "payload": payload})

    monkeypatch.setattr(queue_mod, "_dispatch_now", _fake_dispatch)

    async def _run():
        await ensure_db_initialized()
        # 1. Rollback must NOT dispatch
        async with async_session() as db:
            await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name="cleanup_expired_sessions",
                payload={"x": "rollback"},
                idempotency_key=f"rb-{uuid.uuid4().hex[:8]}",
            )
            assert len(dispatched) == 0
            await db.rollback()
            assert len(dispatched) == 0

        # 2. Commit MUST dispatch only after commit
        async with async_session() as db:
            j = await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name="cleanup_expired_sessions",
                payload={"x": "commit"},
                idempotency_key=f"cm-{uuid.uuid4().hex[:8]}",
            )
            assert len(dispatched) == 0
            await db.commit()
            assert len(dispatched) == 1
            assert dispatched[0]["job_id"] == j["job_id"]

    asyncio.run(_run())


def test_savepoint_preserves_outer_transaction_on_duplicate_idempotency():
    idem = f"sp-{uuid.uuid4().hex[:8]}"
    ev_idem = f"ev-sp-{uuid.uuid4().hex[:8]}"

    async def _run():
        await ensure_db_initialized()
        async with async_session() as db:
            await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name="cleanup_expired_sessions",
                payload={},
                idempotency_key=idem,
            )
            await db.commit()

        # Now start a new transaction with an uncommitted OutboxEvent, then hit duplicate enqueue_job
        async with async_session() as db:
            ev = await OutboxPublisher.record_event(
                db=db,
                event_type="order.paid",
                aggregate_type="order",
                aggregate_id="ORD-SP-1",
                payload={"order_id": "ORD-SP-1"},
                idempotency_key=ev_idem,
            )
            dup = await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name="cleanup_expired_sessions",
                payload={},
                idempotency_key=idem,
            )
            assert dup["deduplicated"] is True
            await db.commit()

            res = await db.execute(select(OutboxEvent).where(OutboxEvent.id == ev.id))
            assert res.scalar_one_or_none() is not None

    asyncio.run(_run())


def test_rabbitmq_dispatch_does_not_allow_payload_to_overwrite_job_id(monkeypatch):
    import backend.app.core.queue as queue_mod

    captured = {}

    class _FakeActor:
        def send_with_options(self, kwargs):
            captured.update(kwargs)

    monkeypatch.setitem(queue_mod._dramatiq_actors, "cleanup_expired_sessions", _FakeActor())
    queue_mod._dispatch_now(
        mode="rabbitmq",
        job_id="job-real-123",
        task_name="cleanup_expired_sessions",
        payload={"job_id": "job-spoofed-999", "foo": "bar"},
    )
    assert captured["job_id"] == "job-real-123"
    assert captured["foo"] == "bar"
