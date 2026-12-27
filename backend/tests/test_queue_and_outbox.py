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
    renew_job_lease,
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
    from datetime import datetime, timedelta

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

            # Attempt 1 -> status='failed' with next_retry_at (~5s backoff)
            with pytest.raises(RuntimeError):
                await execute_job_with_tracking(j1["job_id"], task_name, {"x": 1})

            res1 = await db.execute(select(BackgroundJob).where(BackgroundJob.id == j1["job_id"]))
            row1 = res1.scalar_one()
            await db.refresh(row1)
            assert row1.status == "failed"
            assert row1.attempts == 1
            assert row1.next_retry_at is not None
            assert row1.next_retry_at > datetime.utcnow()

            # Immediate retry before next_retry_at MUST NOT reclaim the job
            early_res = await execute_job_with_tracking(j1["job_id"], task_name, {"x": 1})
            assert early_res is None
            await db.refresh(row1)
            assert row1.attempts == 1

            # Simulate backoff window elapsed -> Attempt 2 (max_retries=2) -> status='dlq'
            row1.next_retry_at = datetime.utcnow() - timedelta(seconds=1)
            await db.commit()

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


def test_admin_handout_and_jobs_endpoints(monkeypatch):
    from backend.app.core.config import settings
    monkeypatch.setattr(settings, "AI_FEATURES_ENABLED", True)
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
    from backend.tests.auth_helpers import register_and_verify_student
    reg = register_and_verify_student(
        client,
        full_name="دانشجوی پرداخت",
        phone=phone,
        password="Password123!",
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

    from backend.app.core.config import settings
    with __import__("unittest.mock", fromlist=["patch"]).patch.object(settings, "AI_FEATURES_ENABLED", True):
        res_sum = client.get(f"/api/v1/courses/{course_id}/chapters/{chapter_id}/summary")
        assert res_sum.status_code == 200, res_sum.text
        assert res_sum.json()["summary_fa"] == "این خلاصه از دیتابیس مشترک خوانده شده است."

        res_sub = client.get(f"/api/v1/courses/{course_id}/chapters/{chapter_id}/subtitles")
        assert res_sub.status_code == 200, res_sub.text
        assert res_sub.json()["cues"][0]["text"]["fa"] == "زیرنویس دیتابیس"


def test_pdf_zero_pages_does_not_fallback_to_raw_binary_text(tmp_path, monkeypatch):
    from backend.app.services.auto_media_pipeline import extract_text_from_pdf_or_doc, ingest_course_handout_in_background
    from backend.app.services.storage_service import storage_service

    monkeypatch.setattr(storage_service, "local_upload_dir", tmp_path)
    bad_pdf = tmp_path / "scanned_empty.pdf"
    bad_pdf.write_bytes(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n")

    pages = extract_text_from_pdf_or_doc(bad_pdf)
    assert pages == []

    # Production path containment must block traversal and arbitrary outside paths
    assert storage_service.resolve_to_local_path("/static/uploads/../../etc/passwd") == (None, False)
    outside_dir = tmp_path.parent / f"outside_{uuid.uuid4().hex[:6]}.pdf"
    outside_dir.write_bytes(b"%PDF-1.4\n")
    try:
        assert storage_service.resolve_to_local_path(str(outside_dir)) == (None, False)
    finally:
        outside_dir.unlink(missing_ok=True)

    async def _run():
        await ensure_db_initialized()
        with pytest.raises(ValueError, match="No extractable text"):
            await ingest_course_handout_in_background(
                course_id="course-ishraq",
                course_title="حکمت اشراق",
                handout_title="جزوه اسکن‌شده",
                file_url=f"/static/uploads/{bad_pdf.name}",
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

        # Backoff window must prevent immediate premature reclaim; advance next_retry_at to simulate elapsed backoff
        from datetime import datetime, timedelta

        async with async_session() as db:
            job_row = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == job_id))).scalar_one()
            assert job_row.status == "failed"
            assert job_row.next_retry_at is not None and job_row.next_retry_at > datetime.utcnow()
            job_row.next_retry_at = datetime.utcnow() - timedelta(seconds=1)
            await db.commit()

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
        for q_name in ALL_QUEUES:
            q_ok = ch.queue_declare(queue=q_name, passive=True)
            dlq_ok = ch.queue_declare(queue=get_dlq_name(q_name), passive=True)
            assert q_ok is not None
            assert dlq_ok is not None
    finally:
        conn.close()

    # Verify MinIO/RustFS upload + resolve_to_local_path download + delete cleanup
    svc = StorageService()
    assert svc.is_s3_enabled() is True
    url = svc.upload_file(b"integration-test-payload", f"ci_probe_{uuid.uuid4().hex[:8]}.txt", "text/plain")
    local_path, is_temp = svc.resolve_to_local_path(url)
    assert is_temp is True
    assert local_path is not None and local_path.exists()
    assert local_path.read_bytes() == b"integration-test-payload"
    local_path.unlink(missing_ok=True)
    assert svc.delete_file(url) is True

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

                pub_res = await OutboxPublisher.publish_pending(db, limit=200)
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
                        return row
                await asyncio.sleep(0.25)
            return None

        completed_row = asyncio.run(_wait_for_completion())
        assert completed_row is not None
        assert completed_row.status == "completed"
        assert completed_row.completed_at is not None
        assert completed_row.locked_by is None
        assert completed_row.lease_expires_at is None
        assert isinstance(completed_row.result_json, dict)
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
    from backend.app.core.config import settings
    from backend.app.core.queue import QueueUnavailableError
    monkeypatch.setattr(settings, "AI_FEATURES_ENABLED", True)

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
    from backend.app.core.config import settings
    from backend.app.core.queue import QueueUnavailableError
    from backend.app.services.course_service import course_service
    monkeypatch.setattr(settings, "AI_FEATURES_ENABLED", True)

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
    from backend.app.services.course_service import course_service

    paid_id = f"course-paid-sum-{uuid.uuid4().hex[:8]}"
    course_service.courses.append(
        {
            "id": paid_id,
            "title": "دوره پولی آزمون خلاصه",
            "price": "480,000 تومان",
            "syllabus": [{"id": 1, "title": "جلسه ۱"}, {"id": 2, "title": "جلسه ۲"}],
        }
    )
    try:
        # 1. Paid course without auth -> 401
        res_anon = client.get(f"/api/v1/courses/{paid_id}/chapters/2/summary")
        assert res_anon.status_code == 401

        # 2. Paid course with non-enrolled student -> 403
        phone = f"0918{uuid.uuid4().int % 10000000:07d}"
        from backend.tests.auth_helpers import register_and_verify_student
        reg = register_and_verify_student(
            client,
            full_name="دانشجوی غیرثبت‌نامی",
            phone=phone,
            password="Password123!",
        )
        assert reg.status_code == 200
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        res_forbidden = client.get(f"/api/v1/courses/{paid_id}/chapters/2/summary", headers=headers)
        assert res_forbidden.status_code == 403
    finally:
        course_service.courses = [c for c in course_service.courses if c.get("id") != paid_id]

    # 3. Missing summary must not return fake auto_indexed=True text
    res_missing = client.get("/api/v1/courses/course-ishraq/chapters/999/summary")
    assert res_missing.status_code == 200
    body = res_missing.json()
    assert body["auto_indexed"] is False
    assert body["summary_fa"] is None
    assert body["status"] in ("not_available", "processing", "coming_soon")


def test_send_class_reminder_sms_idempotency():
    admin_tok = _login_admin()
    headers = {"Authorization": f"Bearer {admin_tok}"}

    # Ensure at least one student is enrolled with a mobile number in course-ishraq
    phone = f"0919{uuid.uuid4().int % 10000000:07d}"
    from backend.tests.auth_helpers import register_and_verify_student
    reg = register_and_verify_student(
        client,
        full_name="دانشجوی پیامک",
        phone=phone,
        password="Password123!",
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


def test_job_lease_heartbeat_prevents_concurrent_claim_and_stops_on_owner_mismatch(monkeypatch):
    from datetime import datetime, timedelta
    import backend.app.core.queue as queue_mod

    monkeypatch.setattr(queue_mod, "_dispatch_now", lambda *args, **kwargs: None)
    exec_count = 0
    observed_expiries = []

    async def _long_handler(job_id_holder: dict[str, str], **kwargs):
        nonlocal exec_count
        exec_count += 1
        jid = job_id_holder["id"]
        # Sleep longer than lease_seconds=0.8 while heartbeat_interval=0.12 renews the lease
        for _ in range(6):
            await asyncio.sleep(0.18)
            async with async_session() as db:
                row = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == jid))).scalar_one()
                observed_expiries.append((row.locked_by, row.lease_expires_at))
                # Concurrent claim attempt mid-flight MUST be blocked because lease was renewed
                dup = await execute_job_with_tracking(jid, task_name, {"job_id_holder": job_id_holder}, lease_seconds=0.8, heartbeat_interval=0.12)
                assert dup is None
                # OutboxPublisher recovery MUST NOT reclaim an actively heartbeating job
                pub = await OutboxPublisher.publish_pending(db, limit=10)
                assert pub is not None
                await db.refresh(row)
                assert row.status == "running"
        return {"ok": True}

    task_name = f"test_hb_{uuid.uuid4().hex[:6]}"
    register_task_handler(task_name, QUEUE_MAINTENANCE, _long_handler, max_retries=2)

    async def _run():
        await ensure_db_initialized()
        async with async_session() as db:
            j = await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name=task_name,
                payload={"job_id_holder": {}},
                idempotency_key=f"hb-{uuid.uuid4().hex[:8]}",
            )
            await db.commit()
            jid = j["job_id"]

        res = await execute_job_with_tracking(
            jid,
            task_name,
            {"job_id_holder": {"id": jid}},
            lease_seconds=0.8,
            heartbeat_interval=0.12,
        )
        assert res == {"ok": True}
        assert exec_count == 1
        # Verify lease_expires_at actually advanced across heartbeats
        exp_times = [exp for _, exp in observed_expiries if exp is not None]
        assert len(exp_times) >= 2
        assert exp_times[-1] > exp_times[0]

        # Test owner-token protection: renew_job_lease & heartbeat MUST NOT touch lease owned by another worker
        async with async_session() as db:
            j2 = await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name=task_name,
                payload={"job_id_holder": {}},
                idempotency_key=f"hb-steal-{uuid.uuid4().hex[:8]}",
            )
            await db.commit()
            jid2 = j2["job_id"]

        other_expiry = datetime.utcnow() + timedelta(seconds=120)

        async def _steal_midflight(**kwargs):
            # Simulate another worker taking ownership of jid2 mid-execution
            async with async_session() as db:
                row = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == jid2))).scalar_one()
                row.locked_by = "worker-other-owner"
                row.lease_expires_at = other_expiry
                await db.commit()
            # Wrong token renewal MUST return False and MUST NOT touch other worker's lease
            assert await renew_job_lease(jid2, "worker-wrong-token", lease_seconds=300) is False
            await asyncio.sleep(0.22)
            return {"stale_result": True}

        steal_task = f"test_hb_steal_{uuid.uuid4().hex[:6]}"
        register_task_handler(steal_task, QUEUE_MAINTENANCE, _steal_midflight, max_retries=2)
        res2 = await execute_job_with_tracking(
            jid2,
            steal_task,
            {},
            lease_seconds=0.3,
            heartbeat_interval=0.05,
        )
        assert res2 == {"stale_result": True}

        async with async_session() as db:
            row2 = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == jid2))).scalar_one()
            # Other worker's lock & lease must remain completely intact and status must NOT be overwritten to completed
            assert row2.status == "running"
            assert row2.locked_by == "worker-other-owner"
            assert row2.lease_expires_at == other_expiry

    asyncio.run(_run())


def test_failed_job_next_retry_at_exponential_backoff_and_outbox_recovery(monkeypatch):
    from datetime import datetime, timedelta
    import backend.app.core.queue as queue_mod

    dispatched = []
    monkeypatch.setattr(queue_mod, "_dispatch_now", lambda mode, job_id, task_name, payload: dispatched.append(job_id))

    should_fail = {"active": True}

    async def _flaky_handler(**kwargs):
        if should_fail["active"]:
            raise RuntimeError("transient downstream timeout")
        return {"recovered": True}

    task_name = f"test_backoff_rec_{uuid.uuid4().hex[:6]}"
    register_task_handler(task_name, QUEUE_MAINTENANCE, _flaky_handler, max_retries=4)

    async def _run():
        await ensure_db_initialized()
        async with async_session() as db:
            j = await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name=task_name,
                payload={},
                idempotency_key=f"bk-{uuid.uuid4().hex[:8]}",
                max_retries=4,
            )
            await db.commit()
            jid = j["job_id"]

        dispatched.clear()

        # Attempt 1 fails -> backoff 5s
        t1 = datetime.utcnow()
        with pytest.raises(RuntimeError):
            await execute_job_with_tracking(jid, task_name, {})
        async with async_session() as db:
            row = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == jid))).scalar_one()
            assert row.status == "failed"
            assert row.attempts == 1
            delta1 = (row.next_retry_at - t1).total_seconds()
            assert 3.0 <= delta1 <= 7.0
            # OutboxPublisher MUST NOT dispatch before next_retry_at
            pub_early = await OutboxPublisher.publish_pending(db, limit=20)
            assert jid not in dispatched
            assert pub_early is not None

            # Simulate 5s elapsed -> Attempt 2 fails -> backoff 10s
            row.next_retry_at = datetime.utcnow() - timedelta(seconds=1)
            await db.commit()

        t2 = datetime.utcnow()
        with pytest.raises(RuntimeError):
            await execute_job_with_tracking(jid, task_name, {})
        async with async_session() as db:
            row = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == jid))).scalar_one()
            assert row.status == "failed"
            assert row.attempts == 2
            delta2 = (row.next_retry_at - t2).total_seconds()
            assert 8.0 <= delta2 <= 12.0

            # Simulate 10s elapsed -> OutboxPublisher recovers due failed job and dispatches it
            row.next_retry_at = datetime.utcnow() - timedelta(seconds=1)
            await db.commit()
            pub_due = await OutboxPublisher.publish_pending(db, limit=20)
            assert pub_due["published"] >= 1
            assert jid in dispatched
            await db.refresh(row)
            assert row.status == "pending"
            assert row.next_retry_at is None

        # Attempt 3 succeeds
        should_fail["active"] = False
        res = await execute_job_with_tracking(jid, task_name, {})
        assert res == {"recovered": True}
        async with async_session() as db:
            row = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == jid))).scalar_one()
            assert row.status == "completed"
            assert row.next_retry_at is None

    asyncio.run(_run())


def test_enqueue_job_requires_db_and_enqueue_task_uses_outbox(monkeypatch):
    import backend.app.core.queue as queue_mod
    from backend.app.core.worker import enqueue_task

    monkeypatch.setattr(queue_mod, "_dispatch_now", lambda *args, **kwargs: None)

    async def _run():
        await ensure_db_initialized()
        with pytest.raises(ValueError, match="AsyncSession"):
            await enqueue_job(None, QUEUE_MAINTENANCE, "cleanup_expired_sessions", {})

        res = await enqueue_task("cleanup_expired_sessions")
        assert res["enqueued"] is True
        jid = res["job_id"]

        async with async_session() as db:
            job = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == jid))).scalar_one_or_none()
            ev = (await db.execute(select(OutboxEvent).where(OutboxEvent.idempotency_key == f"job:{jid}"))).scalar_one_or_none()
            assert job is not None
            assert ev is not None
            assert ev.event_type == "background_job.dispatch"

    asyncio.run(_run())


def test_conftest_preserves_live_queue_env_when_forced(tmp_path):
    import subprocess
    import json

    script = (
        "import os, json, sys, shutil; "
        "sys.path.insert(0, '.'); "
        "import backend.tests.conftest as ct; "
        "from backend.app.core.config import settings; "
        "res = {'env': os.environ.get('ENVIRONMENT'), 'testing': os.environ.get('TESTING'), "
        "'s_env': settings.ENVIRONMENT, 's_testing': settings.TESTING, 'q': settings.QUEUE_BACKEND}; "
        "shutil.rmtree(ct.TEMP_DB_DIR, ignore_errors=True); "
        "print(json.dumps(res))"
    )
    env = os.environ.copy()
    env["FORCE_LIVE_QUEUE_TEST"] = "1"
    env["TESTING"] = "0"
    env["ENVIRONMENT"] = "staging"
    env["QUEUE_BACKEND"] = "rabbitmq"
    env["FORCE_S3_TEST"] = "1"
    proc = subprocess.run(
        [sys.executable, "-c", script],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(proc.stdout.strip().splitlines()[-1])
    assert payload == {
        "env": "staging",
        "testing": "0",
        "s_env": "staging",
        "s_testing": False,
        "q": "rabbitmq",
    }


def test_alembic_0002_upgrade_downgrade_upgrade_fresh_and_preexisting_0001(tmp_path):
    from alembic import command
    from alembic.config import Config
    import sqlalchemy as sa
    from backend.app.models.database import Base
    import backend.app.models.models  # noqa: F401

    ini_path = os.path.abspath("backend/alembic.ini")
    expected_tables = set(Base.metadata.tables.keys())
    initial_0001_tables = {
        "categories",
        "courses",
        "lessons",
        "users",
        "user_sessions",
        "enrollments",
        "user_favorites",
        "orders",
        "order_items",
        "analytics_logs",
    }

    def _inspect_schema(db_url: str):
        eng = sa.create_engine(db_url)
        try:
            insp = sa.inspect(eng)
            tables = set(insp.get_table_names()) - {"alembic_version"}
            cols_by_table = {t: {c["name"] for c in insp.get_columns(t)} for t in tables}
            return tables, cols_by_table
        finally:
            eng.dispose()

    # 1. Fresh database: upgrade head -> downgrade 0001 -> upgrade head
    fresh_db = tmp_path / "fresh_alembic.db"
    fresh_url = f"sqlite:///{fresh_db.as_posix()}"
    cfg_fresh = Config(ini_path)
    cfg_fresh.set_main_option("sqlalchemy.url", fresh_url)

    command.upgrade(cfg_fresh, "head")
    t_up1, cols_up1 = _inspect_schema(fresh_url)
    assert t_up1 == expected_tables
    for tbl_name, tbl_obj in Base.metadata.tables.items():
        expected_cols = {c.name for c in tbl_obj.columns}
        assert cols_up1[tbl_name] == expected_cols, f"Column mismatch on {tbl_name}: {cols_up1[tbl_name]} vs {expected_cols}"

    command.downgrade(cfg_fresh, "0001_initial_schema")
    t_down, cols_down = _inspect_schema(fresh_url)
    assert t_down == initial_0001_tables
    assert "is_comment_banned" not in cols_down["users"]

    command.upgrade(cfg_fresh, "head")
    t_up2, cols_up2 = _inspect_schema(fresh_url)
    assert t_up2 == expected_tables
    for tbl_name, tbl_obj in Base.metadata.tables.items():
        expected_cols = {c.name for c in tbl_obj.columns}
        assert cols_up2[tbl_name] == expected_cols

    # 2. Representative pre-existing 0001_initial_schema database with seeded baseline rows
    pre_db = tmp_path / "preexisting_0001.db"
    pre_url = f"sqlite:///{pre_db.as_posix()}"
    cfg_pre = Config(ini_path)
    cfg_pre.set_main_option("sqlalchemy.url", pre_url)

    command.upgrade(cfg_pre, "0001_initial_schema")
    t_base, _ = _inspect_schema(pre_url)
    assert t_base == initial_0001_tables

    eng_pre = sa.create_engine(pre_url)
    try:
        with eng_pre.begin() as conn:
            conn.execute(
                sa.text(
                    "INSERT INTO users (id, mobile, full_name, hashed_password, role, is_active) "
                    "VALUES ('u-pre-1', '09121112233', 'Pre Existing', 'hash', 'student', 1)"
                )
            )
            conn.execute(
                sa.text(
                    "INSERT INTO courses (id, title_fa, slug, course_type, is_published) "
                    "VALUES ('c-pre-1', 'دوره قدیمی', 'c-pre-1', 'offline', 1)"
                )
            )
            conn.execute(
                sa.text(
                    "INSERT INTO enrollments (id, user_id, course_id, status) "
                    "VALUES ('e-pre-1', 'u-pre-1', 'c-pre-1', 'active')"
                )
            )
    finally:
        eng_pre.dispose()

    command.upgrade(cfg_pre, "head")
    t_pre_up, cols_pre_up = _inspect_schema(pre_url)
    assert t_pre_up == expected_tables
    assert "is_comment_banned" in cols_pre_up["users"]

    command.downgrade(cfg_pre, "0001_initial_schema")
    t_pre_down, _ = _inspect_schema(pre_url)
    assert t_pre_down == initial_0001_tables

    command.upgrade(cfg_pre, "head")
    t_pre_reup, _ = _inspect_schema(pre_url)
    assert t_pre_reup == expected_tables

    # Verify pre-existing rows survived upgrade -> downgrade -> upgrade intact
    eng_check = sa.create_engine(pre_url)
    try:
        with eng_check.connect() as conn:
            u_row = conn.execute(sa.text("SELECT mobile FROM users WHERE id='u-pre-1'")).fetchone()
            e_row = conn.execute(sa.text("SELECT course_id FROM enrollments WHERE id='e-pre-1'")).fetchone()
            assert u_row and u_row[0] == "09121112233"
            assert e_row and e_row[0] == "c-pre-1"
    finally:
        eng_check.dispose()


def test_init_broker_rebinds_actors_and_mocked_live_outbox_to_worker_e2e(monkeypatch):
    """
    Verifies locally (even without live RabbitMQ installed) that:
    1. init_broker(force_reinit=True) in rabbitmq mode re-binds previously registered tasks onto the new broker.
    2. OutboxPublisher.publish_pending() -> RabbitMQ actor dispatch -> actor execution -> DB BackgroundJob completion.
    """
    import types
    import sys as _sys
    import backend.app.core.queue as queue_mod
    import backend.app.core.worker  # noqa: F401
    from backend.app.core.config import settings

    sent_messages = []

    class _FakeBroker:
        def __init__(self, *args, **kwargs):
            self.actors = {}

        def declare_actor(self, actor):
            self.actors[actor.actor_name] = actor

    class _FakeActor:
        def __init__(self, fn, actor_name, queue_name, broker):
            self.fn = fn
            self.actor_name = actor_name
            self.queue_name = queue_name
            self.broker = broker
            broker.declare_actor(self)

        def send_with_options(self, kwargs):
            sent_messages.append((self.actor_name, self.queue_name, kwargs, self.broker))

    active_broker_holder = {"broker": None}

    fake_dramatiq = types.ModuleType("dramatiq")

    def _set_broker(b):
        active_broker_holder["broker"] = b

    def _actor(actor_name, queue_name, **kwargs):
        def _dec(fn):
            return _FakeActor(fn, actor_name, queue_name, active_broker_holder["broker"])
        return _dec

    fake_dramatiq.set_broker = _set_broker
    fake_dramatiq.actor = _actor

    fake_rmq_mod = types.ModuleType("dramatiq.brokers.rabbitmq")

    class _FakeRabbitmqBroker(_FakeBroker):
        pass

    fake_rmq_mod.RabbitmqBroker = _FakeRabbitmqBroker

    fake_mw_mod = types.ModuleType("dramatiq.middleware")
    fake_mw_mod.AsyncIO = lambda: object()
    fake_mw_mod.Retries = lambda **kw: object()

    monkeypatch.setitem(_sys.modules, "dramatiq", fake_dramatiq)
    monkeypatch.setitem(_sys.modules, "dramatiq.brokers", types.ModuleType("dramatiq.brokers"))
    monkeypatch.setitem(_sys.modules, "dramatiq.brokers.rabbitmq", fake_rmq_mod)
    monkeypatch.setitem(_sys.modules, "dramatiq.middleware", fake_mw_mod)

    monkeypatch.setattr(settings, "TESTING", False)
    monkeypatch.setattr(settings, "ENVIRONMENT", "staging")
    monkeypatch.setattr(settings, "QUEUE_BACKEND", "rabbitmq")
    monkeypatch.setenv("TESTING", "0")
    monkeypatch.setattr(queue_mod, "_is_rabbitmq_reachable", lambda url, timeout=1.0: True)
    monkeypatch.setattr(queue_mod, "_declare_rabbitmq_queues_with_dlq", lambda url: None)

    broker1, mode1 = queue_mod.init_broker(force_reinit=True)
    assert mode1 == "rabbitmq"
    assert "cleanup_expired_sessions" in broker1.actors

    # Re-initializing broker MUST rebind all tasks to the new broker instance
    broker2, mode2 = queue_mod.init_broker(force_reinit=True)
    assert mode2 == "rabbitmq"
    assert broker2 is not broker1
    assert "cleanup_expired_sessions" in broker2.actors
    assert queue_mod._dramatiq_actors["cleanup_expired_sessions"].broker is broker2

    async def _run():
        await ensure_db_initialized()
        with monkeypatch.context() as mp:
            mp.setattr(queue_mod, "_ensure_session_dispatch_hooks", lambda db: None)
            async with async_session() as db:
                j = await enqueue_job(
                    db=db,
                    queue_name=QUEUE_MAINTENANCE,
                    task_name="cleanup_expired_sessions",
                    payload={},
                    idempotency_key=f"mock-e2e-{uuid.uuid4().hex[:8]}",
                )
                await db.commit()
                jid = j["job_id"]

        async with async_session() as db:
            pub_res = await OutboxPublisher.publish_pending(db, limit=50)
            assert pub_res["published"] >= 1
            ev = (await db.execute(select(OutboxEvent).where(OutboxEvent.idempotency_key == f"job:{jid}"))).scalar_one()
            assert ev.status == "published"

        matched = [m for m in sent_messages if m[0] == "cleanup_expired_sessions" and m[2].get("job_id") == jid]
        assert len(matched) == 1
        actor = broker2.actors["cleanup_expired_sessions"]
        await actor.fn(**matched[0][2])

        async with async_session() as db:
            job_row = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == jid))).scalar_one()
            assert job_row.status == "completed"
            assert job_row.locked_by is None
            assert job_row.lease_expires_at is None
            assert isinstance(job_row.result_json, dict)

    try:
        asyncio.run(_run())
    finally:
        monkeypatch.undo()
        queue_mod.init_broker(force_reinit=True)


def test_dispatch_failed_backoff_respects_next_retry_at_and_reaches_dlq(monkeypatch):
    from datetime import datetime, timedelta
    import backend.app.core.queue as queue_mod

    monkeypatch.setattr(queue_mod, "_dispatch_now", lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("broker down")))

    async def _run():
        await ensure_db_initialized()
        async with async_session() as db:
            j = await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name="cleanup_expired_sessions",
                payload={},
                idempotency_key=f"df-bk-{uuid.uuid4().hex[:8]}",
                max_retries=2,
            )
            await db.commit()
            jid = j["job_id"]

        async with async_session() as db:
            row = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == jid))).scalar_one()
            row.status = "dispatch_failed"
            row.attempts = 0
            row.next_retry_at = None
            await db.commit()

            # Retry 1 fails -> attempts=1, status='dispatch_failed', next_retry_at ~ +5s
            await OutboxPublisher.publish_pending(db, limit=50)
            await db.refresh(row)
            assert row.status == "dispatch_failed"
            assert row.attempts == 1
            assert row.next_retry_at is not None and row.next_retry_at > datetime.utcnow()

            # Before next_retry_at elapses -> must NOT retry
            await OutboxPublisher.publish_pending(db, limit=50)
            await db.refresh(row)
            assert row.attempts == 1

            # Advance next_retry_at -> Retry 2 fails -> max_retries=2 reached -> status='dlq'
            row.next_retry_at = datetime.utcnow() - timedelta(seconds=1)
            await db.commit()
            await OutboxPublisher.publish_pending(db, limit=50)
            await db.refresh(row)
            assert row.status == "dlq"
            assert row.attempts == 2
            assert row.next_retry_at is None

    asyncio.run(_run())


def test_exhausted_job_moves_to_dlq_instead_of_infinite_reclaim(monkeypatch):
    from datetime import datetime, timedelta
    import backend.app.core.queue as queue_mod

    monkeypatch.setattr(queue_mod, "_dispatch_now", lambda *args, **kwargs: None)
    ran = 0

    async def _crash_oom(**kwargs):
        nonlocal ran
        ran += 1
        return {"ran": ran}

    t_name = f"test_oom_{uuid.uuid4().hex[:6]}"
    register_task_handler(t_name, QUEUE_MAINTENANCE, _crash_oom, max_retries=2)

    async def _run():
        await ensure_db_initialized()
        async with async_session() as db:
            j = await enqueue_job(
                db=db,
                queue_name=QUEUE_MAINTENANCE,
                task_name=t_name,
                payload={},
                idempotency_key=f"oom-{uuid.uuid4().hex[:8]}",
                max_retries=2,
            )
            await db.commit()
            jid = j["job_id"]

            row = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == jid))).scalar_one()
            row.status = "running"
            row.attempts = 2
            row.max_retries = 2
            row.locked_by = "crashed-worker"
            row.lease_expires_at = datetime.utcnow() - timedelta(seconds=60)
            await db.commit()

        res = await execute_job_with_tracking(jid, t_name, {})
        assert res is None
        assert ran == 0
        async with async_session() as db:
            row = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == jid))).scalar_one()
            assert row.status == "dlq"
            assert row.locked_by is None
            assert row.lease_expires_at is None

    asyncio.run(_run())


def test_storage_path_containment_blocks_upload_delete_and_uri_escapes(tmp_path):
    from backend.app.services.storage_service import StorageService

    svc = StorageService()
    svc.local_upload_dir = tmp_path
    svc.endpoint_url = None
    svc.access_key = None
    svc.secret_key = None
    svc._initialized = True
    svc._s3_client = None

    with pytest.raises(ValueError, match="Invalid local upload filename"):
        svc.upload_file(b"evil", "../../etc/passwd", "text/plain")
    with pytest.raises(ValueError, match="Invalid local upload filename"):
        svc.upload_file(b"evil", "C:/Windows/win.ini", "text/plain")

    assert svc.delete_file("/static/uploads/../../etc/passwd") is False
    assert svc.resolve_to_local_path("file:///etc/passwd") == (None, False)
    assert svc.resolve_to_local_path("\\\\server\\share\\file.pdf") == (None, False)
    # Even if <local_upload_dir>/etc/passwd existed, an absolute OS path must not resolve
    (tmp_path / "etc").mkdir(parents=True, exist_ok=True)
    (tmp_path / "etc" / "passwd").write_text("trap", encoding="utf-8")
    assert svc.resolve_to_local_path("/etc/passwd") == (None, False)


def test_alembic_0002_offline_postgresql_sql_generation():
    import contextlib
    import io
    from alembic import command
    from alembic.config import Config

    ini_path = os.path.abspath("backend/alembic.ini")
    cfg = Config(ini_path)
    cfg.set_main_option("sqlalchemy.url", "postgresql://user:pass@localhost:5432/hayat_db")

    up_buf = io.StringIO()
    with contextlib.redirect_stdout(up_buf):
        command.upgrade(cfg, "head", sql=True)
    up_sql = up_buf.getvalue()
    assert "CREATE TABLE background_jobs" in up_sql
    assert "CREATE TABLE outbox_events" in up_sql
    assert "is_comment_banned" in up_sql

    down_buf = io.StringIO()
    with contextlib.redirect_stdout(down_buf):
        command.downgrade(cfg, "0002_queue_outbox_schema:0001_initial_schema", sql=True)
    down_sql = down_buf.getvalue()
    assert "DROP TABLE outbox_events" in down_sql
    assert "DROP TABLE background_jobs" in down_sql
    assert "DROP COLUMN is_comment_banned" in down_sql


def test_default_rabbitmq_url_uses_encoded_root_vhost(tmp_path):
    import subprocess
    from pathlib import Path
    import yaml

    repo_root = Path(__file__).resolve().parents[2]

    # 1. Verify Settings default RABBITMQ_URL when RABBITMQ_URL env var is unset or empty and no local .env overrides it
    for env_val in (None, ""):
        env = os.environ.copy()
        if env_val is None:
            env.pop("RABBITMQ_URL", None)
        else:
            env["RABBITMQ_URL"] = env_val
        env["PYTHONPATH"] = str(repo_root)
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "from backend.app.core.config import Settings, settings; "
                    "print(Settings.model_fields['RABBITMQ_URL'].default); "
                    "print(settings.RABBITMQ_URL)"
                ),
            ],
            cwd=str(tmp_path),
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        lines = [ln.strip() for ln in proc.stdout.strip().splitlines() if ln.strip()]
        assert lines == [
            "amqp://guest:guest@localhost:5672/%2F",
            "amqp://guest:guest@localhost:5672/%2F",
        ]

    # 2. Audit Python queue/config and CI/compose/env definitions for invalid :5672// URLs
    queue_src = (repo_root / "backend" / "app" / "core" / "queue.py").read_text(encoding="utf-8")
    config_src = (repo_root / "backend" / "app" / "core" / "config.py").read_text(encoding="utf-8")
    assert ":5672//" not in queue_src
    assert ":5672//" not in config_src
    assert ":5672/%2F" in queue_src
    assert ":5672/%2F" in config_src

    ci_path = repo_root / ".github" / "workflows" / "ci.yml"
    if ci_path.exists():
        ci_text = ci_path.read_text(encoding="utf-8")
        assert ":5672//" not in ci_text
        ci_data = yaml.safe_load(ci_text)
        integ_job = ci_data["jobs"]["integration-queue-minio"]
        rmq_svc_env = integ_job["services"]["rabbitmq"]["env"]
        assert rmq_svc_env["RABBITMQ_DEFAULT_VHOST"] == "/"
        assert rmq_svc_env["RABBITMQ_DEFAULT_USER"] == "guest"
        assert rmq_svc_env["RABBITMQ_DEFAULT_PASS"] == "guest"
        rmq_steps = [s for s in integ_job["steps"] if isinstance(s.get("env"), dict) and "RABBITMQ_URL" in s["env"]]
        assert len(rmq_steps) >= 1
        assert rmq_steps[0]["env"]["RABBITMQ_URL"] == "amqp://guest:guest@localhost:5672/%2F"

    prod_compose = repo_root / "docker-compose.prod.yml"
    if prod_compose.exists():
        prod_text = prod_compose.read_text(encoding="utf-8")
        assert ":5672//" not in prod_text
        prod_data = yaml.safe_load(prod_text)
        assert prod_data["services"]["rabbitmq"]["environment"]["RABBITMQ_DEFAULT_VHOST"] == "/"
        rmq_services = [
            name for name, cfg in prod_data["services"].items()
            if isinstance(cfg.get("environment"), dict) and "RABBITMQ_URL" in cfg["environment"]
        ]
        assert "backend" in rmq_services and "outbox-relay" in rmq_services
        assert any(s.startswith("worker") for s in rmq_services)
        for svc_name in rmq_services:
            rmq_url = prod_data["services"][svc_name]["environment"]["RABBITMQ_URL"]
            assert rmq_url.endswith("@rabbitmq:5672/%2F"), f"{svc_name} has unexpected RABBITMQ_URL: {rmq_url}"

    for rel_path in (".env.production.example", ".env.example", "backend/.env.example", "docker-compose.yml"):
        target = repo_root / rel_path
        if target.exists():
            txt = target.read_text(encoding="utf-8")
            assert "5672//" not in txt, f"Found invalid 5672// pattern in {rel_path}"
            if rel_path == ".env.production.example":
                assert "@rabbitmq:5672/%2F" in txt


def test_declare_rabbitmq_queues_with_dlq_fail_fast_when_required(monkeypatch):
    import socket
    import types
    import sys as _sys
    import backend.app.core.queue as queue_mod
    from backend.app.core.config import settings

    calls = {"url_params": [], "declared": [], "closed": 0}
    behavior = {"connect_error": None, "declare_error": None, "close_error": None}

    class _FakeChannel:
        def queue_declare(self, queue, durable=False, arguments=None):
            if behavior["declare_error"] is not None:
                raise behavior["declare_error"]
            calls["declared"].append((queue, durable, arguments))

    class _FakeConnection:
        is_open = True

        def channel(self):
            return _FakeChannel()

        def close(self):
            calls["closed"] += 1
            self.is_open = False
            if behavior["close_error"] is not None:
                raise behavior["close_error"]

    fake_pika = types.ModuleType("pika")

    def _url_parameters(url):
        calls["url_params"].append(url)
        return {"url": url}

    def _blocking_connection(params):
        if behavior["connect_error"] is not None:
            raise behavior["connect_error"]
        return _FakeConnection()

    fake_pika.URLParameters = _url_parameters
    fake_pika.BlockingConnection = _blocking_connection

    try:
        monkeypatch.setitem(_sys.modules, "pika", fake_pika)
        monkeypatch.setattr(settings, "TESTING", False)
        monkeypatch.setattr(settings, "ENVIRONMENT", "production")
        monkeypatch.setattr(settings, "QUEUE_BACKEND", "rabbitmq")
        monkeypatch.setenv("TESTING", "0")

        # 1. Broker connection failure (e.g. 530 NOT_ALLOWED - vhost not found) must fail fast when required
        behavior["connect_error"] = RuntimeError("ConnectionClosedByBroker: (530) NOT_ALLOWED - vhost not found")
        with pytest.raises(queue_mod.QueueUnavailableError, match="Failed to declare RabbitMQ DLQ topology"):
            queue_mod._declare_rabbitmq_queues_with_dlq("amqp://guest:guest@localhost:5672//")

        # 1b. Required policy must also hold for ENVIRONMENT=production with QUEUE_BACKEND=auto,
        #     and for ENVIRONMENT=staging with QUEUE_BACKEND=rabbitmq (CI mode)
        monkeypatch.setattr(settings, "ENVIRONMENT", "production")
        monkeypatch.setattr(settings, "QUEUE_BACKEND", "auto")
        with pytest.raises(queue_mod.QueueUnavailableError, match="Failed to declare RabbitMQ DLQ topology"):
            queue_mod._declare_rabbitmq_queues_with_dlq("amqp://guest:guest@localhost:5672/%2F")

        monkeypatch.setattr(settings, "ENVIRONMENT", "staging")
        monkeypatch.setattr(settings, "QUEUE_BACKEND", "rabbitmq")
        with pytest.raises(queue_mod.QueueUnavailableError, match="Failed to declare RabbitMQ DLQ topology"):
            queue_mod._declare_rabbitmq_queues_with_dlq("amqp://guest:guest@localhost:5672/%2F")

        # 2. Queue declare failure must fail fast, close the connection, and NOT be masked by conn.close() errors
        behavior["connect_error"] = None
        behavior["declare_error"] = RuntimeError("PRECONDITION_FAILED")
        behavior["close_error"] = RuntimeError("socket already reset during close")
        calls["closed"] = 0
        with pytest.raises(queue_mod.QueueUnavailableError, match="PRECONDITION_FAILED"):
            queue_mod._declare_rabbitmq_queues_with_dlq("amqp://guest:guest@localhost:5672/%2F")
        assert calls["closed"] == 1
        behavior["close_error"] = None

        # 3. init_broker must also fail fast and clear stale _dramatiq_actors when _declare_rabbitmq_queues_with_dlq fails
        class _DummyRabbitmqBroker:
            def __init__(self, url, **kwargs):
                self.url = url
                self.kwargs = kwargs

        fake_dramatiq = types.ModuleType("dramatiq")
        fake_dramatiq.set_broker = lambda b: None
        fake_dramatiq.actor = lambda **kw: (lambda fn: fn)
        fake_rmq_mod = types.ModuleType("dramatiq.brokers.rabbitmq")
        fake_rmq_mod.RabbitmqBroker = _DummyRabbitmqBroker
        fake_mw_mod = types.ModuleType("dramatiq.middleware")
        fake_mw_mod.AsyncIO = lambda: object()
        fake_mw_mod.Retries = lambda **kw: object()
        monkeypatch.setitem(_sys.modules, "dramatiq", fake_dramatiq)
        monkeypatch.setitem(_sys.modules, "dramatiq.brokers", types.ModuleType("dramatiq.brokers"))
        monkeypatch.setitem(_sys.modules, "dramatiq.brokers.rabbitmq", fake_rmq_mod)
        monkeypatch.setitem(_sys.modules, "dramatiq.middleware", fake_mw_mod)
        monkeypatch.setattr(queue_mod, "_is_rabbitmq_reachable", lambda url, timeout=1.0: True)
        monkeypatch.setattr(settings, "RABBITMQ_URL", "amqp://guest:guest@localhost:5672/%2F")
        queue_mod._dramatiq_actors["__stale_test_actor__"] = object()

        with pytest.raises(queue_mod.QueueUnavailableError, match="Failed to declare RabbitMQ DLQ topology"):
            queue_mod.init_broker(force_reinit=True)
        assert queue_mod._broker is None
        assert queue_mod._active_mode is None
        assert "__stale_test_actor__" not in queue_mod._dramatiq_actors

        # 3b. Missing pika module when RabbitMQ is required must fail fast
        monkeypatch.setitem(_sys.modules, "pika", None)
        with pytest.raises(queue_mod.QueueUnavailableError, match="Failed to declare RabbitMQ DLQ topology"):
            queue_mod._declare_rabbitmq_queues_with_dlq("amqp://guest:guest@localhost:5672/%2F")
        monkeypatch.setitem(_sys.modules, "pika", fake_pika)

        # 4. In non-required modes (dev/auto or explicit in_process), topology declaration failure warns without raising
        monkeypatch.setattr(settings, "ENVIRONMENT", "development")
        monkeypatch.setattr(settings, "QUEUE_BACKEND", "auto")
        behavior["connect_error"] = RuntimeError("transient dev warning")
        behavior["declare_error"] = None
        queue_mod._declare_rabbitmq_queues_with_dlq("amqp://guest:guest@localhost:5672/%2F")

        monkeypatch.setattr(settings, "ENVIRONMENT", "production")
        monkeypatch.setattr(settings, "QUEUE_BACKEND", "in_process")
        queue_mod._declare_rabbitmq_queues_with_dlq("amqp://guest:guest@localhost:5672/%2F")

        # 5. Happy path with encoded %2F vhost URL declares every queue and its DLQ durably
        behavior["connect_error"] = None
        behavior["declare_error"] = None
        calls["url_params"].clear()
        calls["declared"].clear()
        calls["closed"] = 0
        queue_mod._declare_rabbitmq_queues_with_dlq("amqp://guest:guest@localhost:5672/%2F")
        assert calls["url_params"] == ["amqp://guest:guest@localhost:5672/%2F"]
        assert calls["closed"] == 1
        declared_names = [q for q, _, _ in calls["declared"]]
        for q_name in ALL_QUEUES:
            assert get_dlq_name(q_name) in declared_names
            assert q_name in declared_names
        for q, durable, args in calls["declared"]:
            assert durable is True
            if q in ALL_QUEUES:
                assert args == queue_mod.get_queue_arguments(q)

        # 6. Full init_broker happy path passes encoded %2F vhost URL (even when settings.RABBITMQ_URL is empty)
        monkeypatch.setattr(settings, "ENVIRONMENT", "staging")
        monkeypatch.setattr(settings, "QUEUE_BACKEND", "rabbitmq")
        monkeypatch.setattr(settings, "RABBITMQ_URL", "")
        calls["url_params"].clear()
        broker, mode = queue_mod.init_broker(force_reinit=True)
        assert mode == "rabbitmq"
        assert broker.url == "amqp://guest:guest@localhost:5672/%2F"
        assert calls["url_params"] == ["amqp://guest:guest@localhost:5672/%2F"]
    finally:
        monkeypatch.undo()
        queue_mod.init_broker(force_reinit=True)

    # 7. _is_rabbitmq_reachable cleanly handles amqps default port 5671 and malformed ports/URLs
    probed = []

    class _FakeSock:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def _fake_create_conn(addr, timeout=0.5):
        probed.append(addr)
        return _FakeSock()

    monkeypatch.setattr(socket, "create_connection", _fake_create_conn)
    assert queue_mod._is_rabbitmq_reachable("amqps://mq.example.com/%2F") is True
    assert probed == [("mq.example.com", 5671)]
    assert queue_mod._is_rabbitmq_reachable("amqp://localhost:badport/%2F") is False
    assert queue_mod._is_rabbitmq_reachable("not-a-valid-url") is False


def test_rabbitmq_outbox_order_paid_and_crash_recovery_mocked(monkeypatch):
    """
    Exercises the OutboxPublisher.publish_pending paths for order.paid and expired
    publishing-lease recovery under QUEUE_BACKEND=rabbitmq with mocked Pika/Dramatiq.
    """
    import types
    import sys as _sys
    from datetime import datetime, timedelta
    import backend.app.core.queue as queue_mod
    import backend.app.core.worker  # noqa: F401
    from backend.app.core.config import settings

    sent_messages = []

    class _FakeChannel:
        def queue_declare(self, queue, durable=False, arguments=None):
            return None

    class _FakeConnection:
        is_open = True

        def channel(self):
            return _FakeChannel()

        def close(self):
            self.is_open = False

    fake_pika = types.ModuleType("pika")
    fake_pika.URLParameters = lambda url: {"url": url}
    fake_pika.BlockingConnection = lambda params: _FakeConnection()

    class _FakeBroker:
        def __init__(self, url, **kwargs):
            self.url = url
            self.actors = {}

        def declare_actor(self, actor):
            self.actors[actor.actor_name] = actor

    class _FakeActor:
        def __init__(self, fn, actor_name, queue_name, broker):
            self.fn = fn
            self.actor_name = actor_name
            self.queue_name = queue_name
            self.broker = broker
            broker.declare_actor(self)

        def send_with_options(self, kwargs):
            sent_messages.append((self.actor_name, self.queue_name, kwargs, self.broker.url))

    active_holder = {"broker": None}
    fake_dramatiq = types.ModuleType("dramatiq")
    fake_dramatiq.set_broker = lambda b: active_holder.__setitem__("broker", b)
    fake_dramatiq.actor = lambda actor_name, queue_name, **kw: (
        lambda fn: _FakeActor(fn, actor_name, queue_name, active_holder["broker"])
    )
    fake_rmq_mod = types.ModuleType("dramatiq.brokers.rabbitmq")
    fake_rmq_mod.RabbitmqBroker = _FakeBroker
    fake_mw_mod = types.ModuleType("dramatiq.middleware")
    fake_mw_mod.AsyncIO = lambda: object()
    fake_mw_mod.Retries = lambda **kw: object()

    try:
        monkeypatch.setitem(_sys.modules, "pika", fake_pika)
        monkeypatch.setitem(_sys.modules, "dramatiq", fake_dramatiq)
        monkeypatch.setitem(_sys.modules, "dramatiq.brokers", types.ModuleType("dramatiq.brokers"))
        monkeypatch.setitem(_sys.modules, "dramatiq.brokers.rabbitmq", fake_rmq_mod)
        monkeypatch.setitem(_sys.modules, "dramatiq.middleware", fake_mw_mod)
        monkeypatch.setattr(settings, "TESTING", False)
        monkeypatch.setattr(settings, "ENVIRONMENT", "staging")
        monkeypatch.setattr(settings, "QUEUE_BACKEND", "rabbitmq")
        monkeypatch.setattr(settings, "RABBITMQ_URL", "amqp://guest:guest@localhost:5672/%2F")
        monkeypatch.setenv("TESTING", "0")
        monkeypatch.setattr(queue_mod, "_is_rabbitmq_reachable", lambda url, timeout=1.0: True)

        broker, mode = queue_mod.init_broker(force_reinit=True)
        assert mode == "rabbitmq"
        assert broker.url == "amqp://guest:guest@localhost:5672/%2F"

        order_pending = f"ORD-RMQ-PUB-{uuid.uuid4().hex[:8]}"
        order_expired = f"ORD-RMQ-EXP-{uuid.uuid4().hex[:8]}"

        async def _run():
            await ensure_db_initialized()
            async with async_session() as db:
                ev_pend = await OutboxPublisher.record_event(
                    db=db,
                    event_type="order.paid",
                    aggregate_type="order",
                    aggregate_id=order_pending,
                    payload={"order_id": order_pending, "user_id": None, "amount": 50000},
                    idempotency_key=f"order.paid:{order_pending}",
                )
                ev_exp = await OutboxPublisher.record_event(
                    db=db,
                    event_type="order.paid",
                    aggregate_type="order",
                    aggregate_id=order_expired,
                    payload={"order_id": order_expired, "user_id": None, "amount": 75000},
                    idempotency_key=f"order.paid:{order_expired}",
                )
                now = datetime.utcnow()
                ev_exp.status = "publishing"
                ev_exp.locked_at = now - timedelta(seconds=120)
                ev_exp.lease_expires_at = now - timedelta(seconds=60)
                await db.commit()

                pub_res = await OutboxPublisher.publish_pending(db, limit=50)
                assert pub_res["published"] >= 2

                r_pend = (await db.execute(select(OutboxEvent).where(OutboxEvent.id == ev_pend.id))).scalar_one()
                r_exp = (await db.execute(select(OutboxEvent).where(OutboxEvent.id == ev_exp.id))).scalar_one()
                assert r_pend.status == "published"
                assert r_exp.status == "published"

            dispatched_orders = {
                msg[2].get("order_id"): msg
                for msg in sent_messages
                if msg[0] == "process_order_paid_side_effects"
            }
            assert order_pending in dispatched_orders
            assert order_expired in dispatched_orders
            assert dispatched_orders[order_pending][1] == QUEUE_ANALYTICS_REPORTS
            assert dispatched_orders[order_pending][3] == "amqp://guest:guest@localhost:5672/%2F"

        asyncio.run(_run())
    finally:
        monkeypatch.undo()
        queue_mod.init_broker(force_reinit=True)


