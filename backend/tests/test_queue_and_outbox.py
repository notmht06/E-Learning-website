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


def test_production_mode_fails_fast_without_rabbitmq(monkeypatch):
    import backend.app.core.queue as queue_mod
    from backend.app.core.config import settings

    monkeypatch.setattr(settings, "TESTING", False)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "QUEUE_BACKEND", "rabbitmq")
    monkeypatch.setenv("TESTING", "0")
    monkeypatch.setattr(queue_mod, "_is_rabbitmq_reachable", lambda url, timeout=1.0: False)
    monkeypatch.setattr(queue_mod, "_active_mode", None)
    monkeypatch.setattr(queue_mod, "_broker", None)

    with pytest.raises(queue_mod.QueueUnavailableError):
        queue_mod.init_broker(force_reinit=True)

    # Restore clean test state
    monkeypatch.undo()
    queue_mod.init_broker(force_reinit=True)


def test_outbox_publish_does_not_mark_published_when_broker_fails(monkeypatch):
    import backend.app.core.queue as queue_mod

    order_id = f"ORD-FAIL-{uuid.uuid4().hex[:8]}"
    idem = f"order.paid:{order_id}"

    def _boom_dispatch(mode, job_id, task_name, payload):
        raise RuntimeError("RabbitMQ connection lost")

    monkeypatch.setattr(queue_mod, "_dispatch_now", _boom_dispatch)

    async def _run():
        await ensure_db_initialized()
        async with async_session() as db:
            ev = await OutboxPublisher.record_event(
                db=db,
                event_type="order.paid",
                aggregate_type="order",
                aggregate_id=order_id,
                payload={"order_id": order_id, "user_id": None, "amount": 10000},
                idempotency_key=idem,
            )
            await db.commit()

            pub_res = await OutboxPublisher.publish_pending(db, limit=50)
            assert pub_res["failed"] >= 1

            res = await db.execute(select(OutboxEvent).where(OutboxEvent.id == ev.id))
            refreshed = res.scalar_one()
            assert refreshed.status == "pending"
            assert refreshed.published_at is None
            assert refreshed.attempts >= 1
            assert "RabbitMQ connection lost" in (refreshed.last_error or "")

    asyncio.run(_run())


def test_order_paid_side_effects_idempotent_and_valid_analytics_log():
    from backend.app.core.worker import process_order_paid_side_effects
    from backend.app.models.models import AnalyticsLog

    order_id = f"ORD-ALOG-{uuid.uuid4().hex[:8]}"

    async def _run():
        await ensure_db_initialized()
        r1 = await process_order_paid_side_effects(order_id=order_id, user_id=None, amount=25000, reference_id="REF-1")
        r2 = await process_order_paid_side_effects(order_id=order_id, user_id=None, amount=25000, reference_id="REF-1")
        assert r1["status"] == "processed"
        assert r2["status"] == "processed"

        async with async_session() as db:
            res = await db.execute(
                select(AnalyticsLog).where(
                    AnalyticsLog.event_type == "order.paid",
                    AnalyticsLog.resource_id == order_id,
                )
            )
            rows = res.scalars().all()
            assert len(rows) == 1

    asyncio.run(_run())


def test_cleanup_expired_sessions_executes_cleanly():
    from backend.app.core.worker import cleanup_expired_sessions

    async def _run():
        await ensure_db_initialized()
        res = await cleanup_expired_sessions()
        assert res["status"] == "cleaned"
        assert isinstance(res["deleted_count"], int)

    asyncio.run(_run())


def test_media_pipeline_fails_on_missing_file_instead_of_fake_transcript():
    from backend.app.services.auto_media_pipeline import (
        ingest_course_handout_in_background,
        process_uploaded_chapter_in_background,
    )

    async def _run():
        await ensure_db_initialized()
        with pytest.raises(FileNotFoundError):
            await process_uploaded_chapter_in_background(
                course_id="course-test",
                course_title="دوره تست",
                chapter_id=99,
                chapter_title="جلسه ناموجود",
                media_url="http://minio:9000/zanjirzan-media/does_not_exist.mp4",
            )
        with pytest.raises(FileNotFoundError):
            await ingest_course_handout_in_background(
                course_id="course-test",
                course_title="دوره تست",
                handout_title="جزوه ناموجود",
                file_url="http://minio:9000/zanjirzan-media/missing_handout.pdf",
            )

    asyncio.run(_run())


def test_storage_service_minio_key_extraction_and_temp_download(monkeypatch):
    from backend.app.services.storage_service import StorageService

    svc = StorageService()
    svc.bucket_name = "zanjirzan-media"
    svc.public_url = "http://minio:9000/zanjirzan-media"

    assert svc.extract_object_key("http://minio:9000/zanjirzan-media/lectures/ep1.mp4") == "lectures/ep1.mp4"
    assert svc.extract_object_key("/static/uploads/local.mp3") == "local.mp3"

    class _FakeS3:
        def download_file(self, bucket, key, filename):
            assert bucket == "zanjirzan-media"
            assert key == "lectures/ep1.mp4"
            with open(filename, "wb") as f:
                f.write(b"fake-video-bytes")

    monkeypatch.setattr(svc, "_get_client", lambda: _FakeS3())
    local_path, is_temp = svc.resolve_to_local_path("http://minio:9000/zanjirzan-media/lectures/ep1.mp4")
    assert is_temp is True
    assert local_path is not None and local_path.exists()
    local_path.unlink(missing_ok=True)


def test_sms_and_email_workers_fail_fast_in_production(monkeypatch):
    from backend.app.core.config import settings
    from backend.app.core.worker import dispatch_bulk_sms, dispatch_email_notification

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setenv("TESTING", "0")
    monkeypatch.delenv("KAVENEGAR_API_KEY", raising=False)
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.setattr(settings, "KAVENEGAR_API_KEY", "", raising=False)

    async def _run():
        with pytest.raises(RuntimeError, match="KAVENEGAR_API_KEY"):
            await dispatch_bulk_sms(phone_numbers=["09120000001"], message_text="test")
        with pytest.raises(RuntimeError, match="SMTP_HOST"):
            await dispatch_email_notification(recipients=["a@b.com"], subject="hi", body="test")

    asyncio.run(_run())


def test_course_summary_and_subtitles_read_from_db_across_containers():
    from backend.app.services.auto_media_pipeline import _save_summary_to_db

    course_id = "course-ishraq"
    chapter_id = 777
    record = {
        "course_id": course_id,
        "chapter_id": chapter_id,
        "chapter_title": "جلسه تست بین‌کانتینری",
        "summary_fa": "این خلاصه از دیتابیس مشترک خوانده شده است.",
        "subtitles": [
            {"id": 1, "start": 0.0, "end": 5.0, "text": {"fa": "زیرنویس دیتابیس", "ar": "زیرنویس دیتابیس", "en": "DB subtitle"}}
        ],
        "transcript_length": 42,
        "auto_indexed": True,
    }

    async def _seed():
        await ensure_db_initialized()
        await _save_summary_to_db(course_id, chapter_id, record)

    asyncio.run(_seed())

    res_sum = client.get(f"/api/v1/courses/{course_id}/chapters/{chapter_id}/summary")
    assert res_sum.status_code == 200, res_sum.text
    assert res_sum.json()["summary_fa"] == "این خلاصه از دیتابیس مشترک خوانده شده است."

    res_sub = client.get(f"/api/v1/courses/{course_id}/chapters/{chapter_id}/subtitles")
    assert res_sub.status_code == 200, res_sub.text
    assert res_sub.json()["cues"][0]["text"]["fa"] == "زیرنویس دیتابیس"


def test_pdf_zero_pages_does_not_fallback_to_raw_binary_text(tmp_path):
    from backend.app.services.auto_media_pipeline import extract_text_from_pdf_or_doc, ingest_course_handout_in_background

    bad_pdf = tmp_path / "scanned_empty.pdf"
    bad_pdf.write_bytes(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n")

    pages = extract_text_from_pdf_or_doc(bad_pdf)
    assert pages == []

    async def _run():
        await ensure_db_initialized()
        with pytest.raises(ValueError, match="No extractable text"):
            await ingest_course_handout_in_background(
                course_id="course-ishraq",
                course_title="حکمت اشراق",
                handout_title="جزوه اسکن‌شده",
                file_url=str(bad_pdf),
            )

    asyncio.run(_run())


def test_sms_retry_preserves_per_recipient_delivery_and_skips_already_sent(monkeypatch):
    import httpx
    import backend.app.core.queue as queue_mod
    from backend.app.core.config import settings
    from backend.app.core.worker import dispatch_bulk_sms

    monkeypatch.setenv("TESTING", "0")
    monkeypatch.setattr(settings, "TESTING", False)
    monkeypatch.setattr(settings, "ENVIRONMENT", "staging")
    monkeypatch.setenv("KAVENEGAR_API_KEY", "test-kavenegar-key")
    monkeypatch.setattr(queue_mod, "_dispatch_now", lambda *args, **kwargs: None)

    sent_calls = []
    fail_second_phone = {"active": True}

    class _FakeResp:
        def __init__(self, status_code: int):
            self.status_code = status_code

    class _FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, data):
            mobile = data["receptor"]
            sent_calls.append(mobile)
            if mobile == "09120000002" and fail_second_phone["active"]:
                return _FakeResp(502)
            return _FakeResp(200)

    monkeypatch.setattr(httpx, "AsyncClient", _FakeAsyncClient)

    task_name = f"test_sms_retry_{uuid.uuid4().hex[:6]}"
    register_task_handler(task_name, QUEUE_NOTIFICATIONS_SMS, dispatch_bulk_sms, max_retries=3)

    async def _run():
        await ensure_db_initialized()
        async with async_session() as db:
            j = await enqueue_job(
                db=db,
                queue_name=QUEUE_NOTIFICATIONS_SMS,
                task_name=task_name,
                payload={"phone_numbers": ["09120000001", "09120000002"], "message_text": "اطلاعیه کلاس"},
                idempotency_key=f"sms-retry-{uuid.uuid4().hex[:8]}",
                max_retries=3,
            )
            await db.commit()
            job_id = j["job_id"]

        # Attempt 1: 09120000001 succeeds, 09120000002 fails -> raises RuntimeError
        with pytest.raises(RuntimeError, match="1/2 recipients"):
            await execute_job_with_tracking(
                job_id,
                task_name,
                {"phone_numbers": ["09120000001", "09120000002"], "message_text": "اطلاعیه کلاس"},
            )
        assert sent_calls == ["09120000001", "09120000002"]

        # Attempt 2: 09120000002 now succeeds; 09120000001 MUST NOT be resent
        fail_second_phone["active"] = False
        sent_calls.clear()
        res = await execute_job_with_tracking(
            job_id,
            task_name,
            {"phone_numbers": ["09120000001", "09120000002"], "message_text": "اطلاعیه کلاس"},
        )
        assert sent_calls == ["09120000002"]
        assert res["sent_count"] == 2

    asyncio.run(_run())


@pytest.mark.skipif(os.getenv("FORCE_S3_TEST") != "1", reason="Requires live RabbitMQ and MinIO services (CI integration job)")
def test_live_rabbitmq_and_minio_integration(monkeypatch):
    import pika
    import backend.app.core.queue as queue_mod
    from backend.app.core.config import settings
    from backend.app.core.queue import get_active_queue_mode, init_broker
    from backend.app.services.storage_service import StorageService

    _, mode = init_broker(force_reinit=True)
    assert mode == "rabbitmq"
    assert get_active_queue_mode() == "rabbitmq"

    # Verify DLQ and canonical queues exist in RabbitMQ
    conn = pika.BlockingConnection(pika.URLParameters(settings.RABBITMQ_URL))
    try:
        ch = conn.channel()
        q_ok = ch.queue_declare(queue=QUEUE_MAINTENANCE, passive=True)
        dlq_ok = ch.queue_declare(queue=get_dlq_name(QUEUE_MAINTENANCE), passive=True)
        assert q_ok is not None
        assert dlq_ok is not None
    finally:
        conn.close()

    # Verify MinIO/RustFS upload + resolve_to_local_path download + cleanup
    svc = StorageService()
    assert svc.is_s3_enabled() is True
    url = svc.upload_file(b"integration-test-payload", f"ci_probe_{uuid.uuid4().hex[:8]}.txt", "text/plain")
    local_path, is_temp = svc.resolve_to_local_path(url)
    assert is_temp is True
    assert local_path is not None and local_path.exists()
    assert local_path.read_bytes() == b"integration-test-payload"
    local_path.unlink(missing_ok=True)

    # End-to-end: OutboxEvent (pending) -> OutboxPublisher.publish_pending() -> RabbitMQ -> Dramatiq Worker -> BackgroundJob(completed)
    import time
    import dramatiq
    import backend.app.core.worker  # noqa: F401 - register actors on broker

    broker, _ = init_broker()
    worker = dramatiq.Worker(broker, queues=[QUEUE_MAINTENANCE], worker_threads=1)
    worker.start()
    try:
        ev_idem = f"e2e-worker-{uuid.uuid4().hex[:8]}"

        async def _enqueue_without_fast_path():
            await ensure_db_initialized()
            async with async_session() as db:
                j = await enqueue_job(
                    db=db,
                    queue_name=QUEUE_MAINTENANCE,
                    task_name="cleanup_expired_sessions",
                    payload={},
                    idempotency_key=ev_idem,
                )
                await db.commit()
                return j["job_id"]

        # Disable after_commit fast-path so the message is ONLY relayed by OutboxPublisher.publish_pending()
        with monkeypatch.context() as mp:
            mp.setattr(queue_mod, "_ensure_session_dispatch_hooks", lambda db: None)
            job_id = asyncio.run(_enqueue_without_fast_path())

        async def _relay_via_outbox():
            async with async_session() as db:
                ev_before = (
                    await db.execute(select(OutboxEvent).where(OutboxEvent.idempotency_key == f"job:{job_id}"))
                ).scalar_one()
                assert ev_before.status == "pending"

                pub_res = await OutboxPublisher.publish_pending(db, limit=50)
                assert pub_res["published"] >= 1

                ev_after = (
                    await db.execute(select(OutboxEvent).where(OutboxEvent.idempotency_key == f"job:{job_id}"))
                ).scalar_one()
                assert ev_after.status == "published"

        asyncio.run(_relay_via_outbox())

        async def _wait_for_completion():
            deadline = time.monotonic() + 15.0
            while time.monotonic() < deadline:
                async with async_session() as db:
                    res = await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id))
                    row = res.scalar_one_or_none()
                    if row and row.status == "completed":
                        return row.status
                await asyncio.sleep(0.25)
            return None

        final_status = asyncio.run(_wait_for_completion())
        assert final_status == "completed"
    finally:
        worker.stop()


def test_outbox_crash_recovery_reclaims_expired_publishing_lease():
    from datetime import datetime, timedelta

    order_id_expired = f"ORD-EXP-{uuid.uuid4().hex[:8]}"
    order_id_active = f"ORD-ACT-{uuid.uuid4().hex[:8]}"

    async def _run():
        await ensure_db_initialized()
        async with async_session() as db:
            ev_exp = await OutboxPublisher.record_event(
                db=db,
                event_type="order.paid",
                aggregate_type="order",
                aggregate_id=order_id_expired,
                payload={"order_id": order_id_expired, "user_id": None, "amount": 10000},
                idempotency_key=f"order.paid:{order_id_expired}",
            )
            ev_act = await OutboxPublisher.record_event(
                db=db,
                event_type="order.paid",
                aggregate_type="order",
                aggregate_id=order_id_active,
                payload={"order_id": order_id_active, "user_id": None, "amount": 10000},
                idempotency_key=f"order.paid:{order_id_active}",
            )
            now = datetime.utcnow()
            # Simulate crashed relay holding an expired lease
            ev_exp.status = "publishing"
            ev_exp.locked_at = now - timedelta(seconds=120)
            ev_exp.lease_expires_at = now - timedelta(seconds=60)
            # Simulate another active relay holding a valid lease
            ev_act.status = "publishing"
            ev_act.locked_at = now
            ev_act.lease_expires_at = now + timedelta(seconds=120)
            await db.commit()

            pub_res = await OutboxPublisher.publish_pending(db, limit=50)
            assert pub_res["published"] >= 1

            r_exp = (await db.execute(select(OutboxEvent).where(OutboxEvent.id == ev_exp.id))).scalar_one()
            assert r_exp.status == "published"
            assert r_exp.published_at is not None
            assert r_exp.last_attempt_at is not None
            assert r_exp.locked_at is None
            assert r_exp.lease_expires_at is None

            r_act = (await db.execute(select(OutboxEvent).where(OutboxEvent.id == ev_act.id))).scalar_one()
            assert r_act.status == "publishing"

    asyncio.run(_run())


def test_enqueue_job_persists_outbox_event_and_recovers_after_crash(monkeypatch):
    import backend.app.core.queue as queue_mod

    idem = f"job-outbox-{uuid.uuid4().hex[:8]}"
    dispatched = []

    def _crash_dispatch(mode, job_id, task_name, payload):
        raise RuntimeError("Simulated crash before broker ack")

    monkeypatch.setattr(queue_mod, "_dispatch_now", _crash_dispatch)

    async def _run():
        await ensure_db_initialized()
        async with async_session() as db:
            j = await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name="cleanup_expired_sessions",
                payload={"reason": "crash_recovery_test"},
                idempotency_key=idem,
            )
            await db.commit()
            job_id = j["job_id"]

        # Verify OutboxEvent was atomically recorded for this job
        async with async_session() as db:
            ev = (
                await db.execute(
                    select(OutboxEvent).where(OutboxEvent.idempotency_key == f"job:{job_id}")
                )
            ).scalar_one_or_none()
            assert ev is not None
            assert ev.event_type == "background_job.dispatch"
            assert ev.status == "pending"

        # Now broker comes back online; relay recovers the pending OutboxEvent
        monkeypatch.setattr(
            queue_mod,
            "_dispatch_now",
            lambda mode, job_id, task_name, payload: dispatched.append((job_id, task_name)),
        )
        async with async_session() as db:
            res = await OutboxPublisher.publish_pending(db, limit=50)
            assert res["published"] >= 1
            ev2 = (
                await db.execute(
                    select(OutboxEvent).where(OutboxEvent.idempotency_key == f"job:{job_id}")
                )
            ).scalar_one()
            assert ev2.status == "published"
            assert any(jid == job_id for jid, _ in dispatched)

    asyncio.run(_run())


def test_admin_chapter_fails_fast_when_queue_unavailable(monkeypatch):
    import backend.app.api.v1.endpoints.admin as admin_ep
    from backend.app.core.queue import QueueUnavailableError

    admin_tok = _login_admin()
    headers = {"Authorization": f"Bearer {admin_tok}"}

    def _boom_queue():
        raise QueueUnavailableError("RabbitMQ is down")

    monkeypatch.setattr(admin_ep, "get_active_queue_mode", _boom_queue)

    res_create = client.post(
        "/api/v1/admin/courses/course-ishraq/chapters",
        json={"title": "جلسه تست Fail-Fast", "duration": "15:00"},
        headers=headers,
    )
    assert res_create.status_code == 503

    res_update = client.put(
        "/api/v1/admin/courses/course-ishraq/chapters/1",
        json={"title": "ویرایش Fail-Fast"},
        headers=headers,
    )
    assert res_update.status_code == 503


def test_admin_chapter_rollback_restores_in_memory_and_db_when_enqueue_fails(monkeypatch):
    import backend.app.api.v1.endpoints.admin as admin_ep
    from backend.app.core.queue import QueueUnavailableError
    from backend.app.services.course_service import course_service

    admin_tok = _login_admin()
    headers = {"Authorization": f"Bearer {admin_tok}"}

    before_len = len(course_service.get_course_by_id("course-ishraq").get("syllabus", []))

    async def _fail_enqueue(*args, **kwargs):
        raise QueueUnavailableError("RabbitMQ vanished during enqueue")

    monkeypatch.setattr(admin_ep, "get_active_queue_mode", lambda: "rabbitmq")
    monkeypatch.setattr(admin_ep, "enqueue_job", _fail_enqueue)

    res = client.post(
        "/api/v1/admin/courses/course-ishraq/chapters",
        json={"title": "فصل شکست‌خورده", "duration": "10:00"},
        headers=headers,
    )
    assert res.status_code == 503
    after_len = len(course_service.get_course_by_id("course-ishraq").get("syllabus", []))
    assert after_len == before_len


def test_storage_fail_closed_in_production_and_private_rag_index(monkeypatch):
    from backend.app.core.config import settings
    from backend.app.services.rag_engine import PERSISTENCE_PATHS
    from backend.app.services.storage_service import StorageService

    for p in PERSISTENCE_PATHS:
        assert "static" not in p.parts

    res_static_json = client.get("/static/uploads/media_transcripts_index.json")
    assert res_static_json.status_code == 403

    monkeypatch.setenv("TESTING", "0")
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "TESTING", False)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")

    svc = StorageService()
    svc.endpoint_url = None
    svc.access_key = None
    svc.secret_key = None

    with pytest.raises(RuntimeError, match="production"):
        svc.upload_file(b"secret-lecture", "secret.mp3", "audio/mpeg")
    with pytest.raises(RuntimeError, match="production"):
        svc.generate_presigned_url("secret.mp3")


def test_paid_course_summary_requires_auth_and_enrollment_and_no_fake_summary():
    # 1. Paid course without auth -> 401
    res_anon = client.get("/api/v1/courses/course-studio-test-2/chapters/2/summary")
    assert res_anon.status_code == 401

    # 2. Paid course with non-enrolled student -> 403
    phone = f"0918{uuid.uuid4().int % 10000000:07d}"
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "دانشجوی غیرثبت‌نامی", "phone": phone, "password": "Password123!"},
    )
    assert reg.status_code == 200
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    res_forbidden = client.get("/api/v1/courses/course-studio-test-2/chapters/2/summary", headers=headers)
    assert res_forbidden.status_code == 403

    # 3. Missing summary must not return fake auto_indexed=True text
    res_missing = client.get("/api/v1/courses/course-ishraq/chapters/999/summary")
    assert res_missing.status_code == 200
    body = res_missing.json()
    assert body["auto_indexed"] is False
    assert body["summary_fa"] is None
    assert body["status"] in ("not_available", "processing")


def test_send_class_reminder_sms_idempotency():
    admin_tok = _login_admin()
    headers = {"Authorization": f"Bearer {admin_tok}"}

    # Ensure at least one student is enrolled with a mobile number in course-ishraq
    phone = f"0919{uuid.uuid4().int % 10000000:07d}"
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "دانشجوی پیامک", "phone": phone, "password": "Password123!"},
    )
    assert reg.status_code == 200
    stu_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    ord_res = client.post(
        "/api/v1/orders/create",
        json={"items": [{"item_id": "course-ishraq", "item_type": "course", "title": "حکمت اشراق", "price": 0}]},
        headers=stu_headers,
    )
    assert ord_res.status_code == 200
    init_res = client.post(
        "/api/v1/payment/init",
        json={"order_id": ord_res.json()["order_id"], "gateway": "zarinpal", "return_url": "http://localhost:3000/cb"},
        headers=stu_headers,
    )
    assert init_res.status_code == 200
    ver_res = client.post(
        "/api/v1/payment/verify",
        json={"authority": init_res.json()["payment_token"], "status": "OK"},
        headers=stu_headers,
    )
    assert ver_res.status_code == 200

    idem = f"rem-{uuid.uuid4().hex[:8]}"
    payload = {
        "course_id": "course-ishraq",
        "session_time_label": "سه‌شنبه ساعت ۱۸",
        "send_sms": True,
        "idempotency_key": idem,
    }
    r1 = client.post("/api/v1/notifications/send-class-reminder", json=payload, headers=headers)
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    assert d1["queued"] is True
    assert d1["deduplicated"] is False

    r2 = client.post("/api/v1/notifications/send-class-reminder", json=payload, headers=headers)
    assert r2.status_code == 200, r2.text
    d2 = r2.json()
    assert d2["deduplicated"] is True
    assert d2["job_id"] == d1["job_id"]
    assert d2["notified_students_count"] == 0


def test_background_job_atomic_claim_prevents_concurrent_and_duplicate_execution(monkeypatch):
    from datetime import datetime, timedelta
    import backend.app.core.queue as queue_mod

    monkeypatch.setattr(queue_mod, "_dispatch_now", lambda *args, **kwargs: None)
    exec_count = 0

    async def _slow_handler(**kwargs):
        nonlocal exec_count
        exec_count += 1
        await asyncio.sleep(0.15)
        return {"ok": True, "count": exec_count}

    task_name = f"test_atomic_claim_{uuid.uuid4().hex[:6]}"
    register_task_handler(task_name, QUEUE_MAINTENANCE, _slow_handler, max_retries=2)

    async def _run():
        await ensure_db_initialized()
        async with async_session() as db:
            j = await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name=task_name,
                payload={"v": 1},
                idempotency_key=f"claim-{uuid.uuid4().hex[:8]}",
            )
            await db.commit()
            job_id = j["job_id"]

        # Concurrent execution of the same job_id: only ONE worker must acquire the lease and run
        res1, res2 = await asyncio.gather(
            execute_job_with_tracking(job_id, task_name, {"v": 1}),
            execute_job_with_tracking(job_id, task_name, {"v": 1}),
        )
        assert exec_count == 1
        assert (res1 is None) ^ (res2 is None)

        # Re-executing an already-completed job must NOT run the handler again
        res3 = await execute_job_with_tracking(job_id, task_name, {"v": 1})
        assert exec_count == 1
        assert res3 == {"ok": True, "count": 1}

        # Expired lease on a crashed 'running' job must be reclaimable
        async with async_session() as db:
            j_stale = await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name=task_name,
                payload={"v": 2},
                idempotency_key=f"stale-{uuid.uuid4().hex[:8]}",
            )
            await db.commit()
            stale_id = j_stale["job_id"]

            row = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == stale_id))).scalar_one()
            row.status = "running"
            row.locked_at = datetime.utcnow() - timedelta(seconds=600)
            row.lease_expires_at = datetime.utcnow() - timedelta(seconds=300)
            row.locked_by = "dead-worker"
            await db.commit()

        res_reclaimed = await execute_job_with_tracking(stale_id, task_name, {"v": 2})
        assert exec_count == 2
        assert res_reclaimed == {"ok": True, "count": 2}

        # OutboxPublisher.publish_pending() must also recover an expired 'running' job
        dispatched_ids = []
        monkeypatch.setattr(
            queue_mod,
            "_dispatch_now",
            lambda mode, job_id, task_name, payload: dispatched_ids.append(job_id),
        )
        async with async_session() as db:
            j_stuck = await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name=task_name,
                payload={"v": 3},
                idempotency_key=f"stuck-{uuid.uuid4().hex[:8]}",
            )
            await db.commit()
            stuck_id = j_stuck["job_id"]

            row_stuck = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == stuck_id))).scalar_one()
            row_stuck.status = "running"
            row_stuck.attempts = 1
            row_stuck.locked_at = datetime.utcnow() - timedelta(seconds=600)
            row_stuck.lease_expires_at = datetime.utcnow() - timedelta(seconds=60)
            row_stuck.locked_by = "crashed-worker"
            await db.commit()

            pub_res = await OutboxPublisher.publish_pending(db, limit=20)
            assert pub_res["published"] >= 1
            assert stuck_id in dispatched_ids

            await db.refresh(row_stuck)
            assert row_stuck.status == "pending"
            assert row_stuck.locked_by is None
            assert row_stuck.lease_expires_at is None

    asyncio.run(_run())


def test_static_uploads_public_access_blocked(tmp_path):
    from backend.app.services.storage_service import StorageService

    for path in (
        "/static/uploads/lecture.mp4",
        "/static/uploads/audio.mp3",
        "/static/uploads/handout.pdf",
        "/static/uploads",
        "/static//uploads/lecture.mp4",
        "/static/./uploads/lecture.mp4",
        "/static/uploads%2flecture.mp4",
    ):
        res = client.get(path)
        assert res.status_code == 403, f"Expected 403 for {path}, got {res.status_code}"

    svc = StorageService()
    svc.local_upload_dir = tmp_path
    svc.endpoint_url = None
    svc.access_key = None
    svc.secret_key = None
    svc._initialized = True
    svc._s3_client = None
    key = svc.upload_file(b"private-bytes", "private_doc.pdf", "application/pdf", private=True)
    assert key == "private_doc.pdf"
