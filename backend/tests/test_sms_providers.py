"""
Unit tests for SMS.ir REST v1 adapter (OTP Verify + Skyroom reminder Verify/Bulk)
and production fail-closed guarantees alongside Kavenegar.
"""
import asyncio
import json
import uuid
import pytest
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.core.queue import QUEUE_NOTIFICATIONS_SMS, enqueue_job, execute_job_with_tracking
from backend.app.core.sms_provider import sms_provider
from backend.app.core.worker import dispatch_bulk_sms
from backend.app.models.database import async_session, ensure_db_initialized
from backend.app.models.models import BackgroundJob


def test_smsir_otp_verify_payload_and_response(monkeypatch):
    captured = {}

    class _FakeResp:
        def __init__(self, code: int, body: dict):
            self._code = code
            self._body = json.dumps(body).encode("utf-8")

        def getcode(self):
            return self._code

        def read(self):
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def _fake_urlopen(req, timeout=8.0):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["x_api_key"] = req.get_header("X-api-key")
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeResp(200, {"status": 1, "message": "موفق", "data": {"messageId": 999}})

    monkeypatch.setattr(settings, "SMS_PROVIDER", "smsir")
    monkeypatch.setattr(settings, "SMSIR_API_KEY", "test-smsir-key")
    monkeypatch.setattr(settings, "SMSIR_OTP_TEMPLATE_ID", "123456")
    monkeypatch.setattr(settings, "SMSIR_OTP_PARAM_NAME", "CODE")
    monkeypatch.setattr("urllib.request.urlopen", _fake_urlopen)

    res = asyncio.run(sms_provider.send_otp_sms("09123456789", "543210"))
    assert res["dispatched"] is True
    assert res["provider"] == "smsir"
    assert captured["url"] == "https://api.sms.ir/v1/send/verify"
    assert captured["method"] == "POST"
    assert captured["x_api_key"] == "test-smsir-key"
    assert captured["body"] == {
        "mobile": "09123456789",
        "templateId": 123456,
        "parameters": [{"name": "CODE", "value": "543210"}],
    }

    # Logical error (HTTP 200 with status != 1) must return dispatched=False
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=8.0: _FakeResp(200, {"status": 0, "message": "اعتبار کافی نیست"}),
    )
    res_fail = asyncio.run(sms_provider.send_otp_sms("09123456789", "543210"))
    assert res_fail["dispatched"] is False
    assert res_fail["provider"] == "smsir"


def test_smsir_otp_fails_closed_in_production_without_credentials(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "OTP_MODE", "production")
    monkeypatch.setattr(settings, "SMS_PROVIDER", "smsir")
    monkeypatch.setattr(settings, "SMSIR_API_KEY", "")
    monkeypatch.setattr(settings, "SMSIR_OTP_TEMPLATE_ID", "")

    res = asyncio.run(sms_provider.send_otp_sms("09120000088", "112233"))
    assert res["dispatched"] is False
    assert res["provider"] == "unconfigured"


def test_smsir_bulk_reminder_uses_verify_template_and_skips_sent_on_retry(monkeypatch):
    import httpx
    import backend.app.core.queue as queue_mod

    monkeypatch.setenv("TESTING", "0")
    monkeypatch.setenv("SMS_PROVIDER", "smsir")
    monkeypatch.setenv("SMSIR_API_KEY", "test-smsir-key")
    monkeypatch.setenv("SMSIR_REMINDER_TEMPLATE_ID", "654321")
    monkeypatch.setattr(settings, "TESTING", False)
    monkeypatch.setattr(settings, "ENVIRONMENT", "staging")
    monkeypatch.setattr(settings, "SMS_PROVIDER", "smsir")
    monkeypatch.setattr(queue_mod, "_dispatch_now", lambda *args, **kwargs: None)

    sent_payloads = []
    fail_second = {"active": True}

    class _FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload
            self.content = json.dumps(payload).encode("utf-8")

        def json(self):
            return self._payload

    class _FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None, data=None):
            assert url == "https://api.sms.ir/v1/send/verify"
            assert headers["x-api-key"] == "test-smsir-key"
            sent_payloads.append(json)
            if fail_second["active"] and json["mobile"] == "09120000002":
                return _FakeResp(200, {"status": 0, "message": "temporary error"})
            return _FakeResp(200, {"status": 1, "message": "موفق"})

    monkeypatch.setattr(httpx, "AsyncClient", _FakeAsyncClient)

    async def _run():
        await ensure_db_initialized()
        payload = {
            "phone_numbers": ["09120000001", "09120000002"],
            "message_text": "یادآوری جلسه آنلاین",
            "course_id": "course-ishraq",
            "course_title": "حکمت اشراق",
            "session_time_label": "سه‌شنبه ۱۸:۰۰",
        }
        async with async_session() as db:
            j = await enqueue_job(
                db=db,
                queue_name=QUEUE_NOTIFICATIONS_SMS,
                task_name="dispatch_bulk_sms",
                payload=payload,
                idempotency_key=f"smsir-retry-{uuid.uuid4().hex[:8]}",
                max_retries=3,
            )
            await db.commit()
            jid = j["job_id"]

        with pytest.raises(RuntimeError, match="1/2 recipients"):
            await execute_job_with_tracking(jid, "dispatch_bulk_sms", payload)
        assert [p["mobile"] for p in sent_payloads] == ["09120000001", "09120000002"]
        assert sent_payloads[0]["templateId"] == 654321
        assert sent_payloads[0]["parameters"] == [
            {"name": "COURSE", "value": "حکمت اشراق"},
            {"name": "TIME", "value": "سه‌شنبه ۱۸:۰۰"},
        ]

        # Advance next_retry_at so retry runs cleanly
        from datetime import datetime, timedelta
        async with async_session() as db:
            row = (await db.execute(select(BackgroundJob).where(BackgroundJob.id == jid))).scalar_one()
            row.next_retry_at = datetime.utcnow() - timedelta(seconds=1)
            await db.commit()

        fail_second["active"] = False
        sent_payloads.clear()
        res = await execute_job_with_tracking(jid, "dispatch_bulk_sms", payload)
        assert res["mode"] == "live_smsir"
        assert res["sent_count"] == 2
        assert [p["mobile"] for p in sent_payloads] == ["09120000002"]

    asyncio.run(_run())


def test_smsir_bulk_fallback_endpoint_and_prod_fail_fast(monkeypatch):
    import httpx

    monkeypatch.setenv("TESTING", "0")
    monkeypatch.setenv("SMS_PROVIDER", "smsir")
    monkeypatch.setenv("SMSIR_API_KEY", "")
    monkeypatch.setenv("SMSIR_REMINDER_TEMPLATE_ID", "")
    monkeypatch.setenv("SMSIR_LINE_NUMBER", "")
    monkeypatch.setattr(settings, "TESTING", False)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "SMS_PROVIDER", "smsir")

    with pytest.raises(RuntimeError, match="SMSIR_API_KEY"):
        asyncio.run(dispatch_bulk_sms(phone_numbers=["09120000001"], message_text="hi"))

    monkeypatch.setenv("SMSIR_API_KEY", "test-smsir-key")
    monkeypatch.setenv("SMSIR_LINE_NUMBER", "30004505000017")
    captured = {}

    class _FakeResp:
        status_code = 200
        content = b'{"status": 1, "message": "ok"}'

        def json(self):
            return {"status": 1, "message": "ok"}

    class _FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None):
            captured["url"] = url
            captured["json"] = json
            return _FakeResp()

    monkeypatch.setattr(httpx, "AsyncClient", _FakeAsyncClient)
    res = asyncio.run(dispatch_bulk_sms(phone_numbers=["09120000001", "09120000002"], message_text="یادآوری"))
    assert res["mode"] == "live_smsir"
    assert res["sent_count"] == 2
    assert captured["url"] == "https://api.sms.ir/v1/send/bulk"
    assert captured["json"]["lineNumber"] == 30004505000017
    assert captured["json"]["mobiles"] == ["09120000001", "09120000002"]
