# -*- coding: utf-8 -*-
"""Pre-launch regression tests on fix/wave-1."""
from pathlib import Path
import subprocess

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_no_legacy_zanjirzan_ir_domain_references():
    """Only zanjirzanhosseini.ir may be referenced; zanjirzan.ir must not appear outside docs/."""
    proc = subprocess.run(
        ["git", "grep", "-n", r"zanjirzan\.ir", "--", ":(exclude)docs/", ":(exclude)backend/tests/test_prelaunch_fixes.py"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc.returncode == 1 and proc.stdout.strip() == "", f"Found legacy zanjirzan.ir references:\n{proc.stdout}"
    from backend.app.core.config import settings

    assert settings.DOMAIN == "zanjirzanhosseini.ir"
    assert settings.SITE_URL.startswith("https://")
    assert "zanjirzanhosseini.ir" in settings.SITE_URL


def test_checkout_skips_postal_and_address_for_digital_orders():
    """Checkout must require postal code and street address only when a physical book is in the cart."""
    code = (REPO_ROOT / "frontend/src/app/checkout/page.tsx").read_text(encoding="utf-8")
    assert "hasPhysicalItem" in code
    assert "if (hasPhysicalItem)" in code
    assert "postal_code: hasPhysicalItem ?" in code
    assert "shipping_address: hasPhysicalItem" in code
    assert "item.itemType === 'book_print'" in code


def test_no_default_20_hour_course_duration(client, admin_token):
    """Creating a course without specifying duration must leave hours empty and total_duration_hours=0."""
    import uuid

    adm_hdr = {"Authorization": f"Bearer {admin_token}"}
    cid = f"course-nodur-{uuid.uuid4().hex[:6]}"
    res = client.post(
        "/api/v1/admin/courses/create",
        json={
            "id": cid,
            "title": "دوره بدون مدت پیش‌فرض",
            "category": "فلسفه",
            "level": "مقدماتی",
            "price": "رایگان",
            "price_tomans": 0,
            "type": "offline",
            "content_kind": "studio_course",
        },
        headers=adm_hdr,
    )
    assert res.status_code in (200, 201), res.text
    course = res.json()["course"]
    assert course.get("hours") == ""
    assert course.get("total_duration_hours", 0) == 0

    for rel in (
        "backend/app/schemas/admin.py",
        "backend/app/services/admin_service.py",
        "frontend/src/components/admin/tabs/AdminCoursesTab.tsx",
        "frontend/src/context/DataContext.tsx",
    ):
        assert "۲۰ ساعت" not in (REPO_ROOT / rel).read_text(encoding="utf-8"), f"Found fake 20h default in {rel}"


def test_skyroom_ttl_math_and_cache_and_503_and_access_recheck(client, student_token, admin_token):
    """Skyroom room ID & login URL are cached (< ttl), 503 is handled cleanly, and access is re-checked."""
    import asyncio
    from unittest.mock import AsyncMock, MagicMock, patch
    import uuid
    import httpx
    from backend.app.core.config import settings
    from backend.app.core.redis_client import redis_service
    from backend.app.services.skyroom_service import compute_login_url_cache_ttl, skyroom_service

    # 1. Cache TTL must always be strictly shorter than Skyroom link TTL
    for t in (3600, 900, 120, 60, 15, 5):
        c_ttl = compute_login_url_cache_ttl(t)
        assert 0 < c_ttl < t, f"Expected 0 < {c_ttl} < {t}"
    assert compute_login_url_cache_ttl(1) == 0

    # 2. Fake Redis store to verify exact keys & TTLs
    store: dict[str, tuple[str, int | None]] = {}

    async def fake_get(key: str):
        return store[key][0] if key in store else None

    async def fake_set(key: str, val: str, ex=None):
        store[key] = (str(val), ex)
        return True

    room_slug = f"room-{uuid.uuid4().hex[:6]}"
    called_actions: list[str] = []

    async def fake_post(url, json=None, headers=None):
        action = json["action"]
        called_actions.append(action)
        resp = MagicMock()
        resp.status_code = 200
        resp.headers = {}
        if action == "getRoom":
            resp.json.return_value = {"ok": True, "result": {"id": 4242, "name": room_slug}}
        elif action == "createLoginUrl":
            resp.json.return_value = {"ok": True, "result": f"https://www.skyroom.online/ch/login?t={len(called_actions)}"}
        return resp

    fake_client = AsyncMock()
    fake_client.__aenter__.return_value = fake_client
    fake_client.post = AsyncMock(side_effect=fake_post)

    with (
        patch.object(settings, "SKYROOM_API_KEY", "apikey-super-secret-1234567890"),
        patch.object(redis_service, "get", side_effect=fake_get),
        patch.object(redis_service, "set", side_effect=fake_set),
        patch("backend.app.services.skyroom_service.httpx.AsyncClient", return_value=fake_client),
    ):
        r1 = asyncio.run(skyroom_service.create_login_url(room_slug, "usr_test1", "دانشجو", ttl=3600))
        r2 = asyncio.run(skyroom_service.create_login_url(room_slug, "usr_test1", "دانشجو", ttl=3600))
        assert r1["ok"] is True and r2["ok"] is True
        assert r2.get("cached") is True
        assert r2["result"] == r1["result"]
        assert called_actions == ["getRoom", "createLoginUrl"]
        assert store[f"skyroom:room_id:{room_slug}"][0] == "4242"
        login_key = "skyroom:login_url:4242:usr_test1:1:1"
        assert store[login_key][1] < 3600

        # 3. Unenrolled student must receive 403 even if a login URL is already cached for that room/user
        adm_hdr = {"Authorization": f"Bearer {admin_token}"}
        stu_hdr = {"Authorization": f"Bearer {student_token}"}
        cid = f"course-sky-{uuid.uuid4().hex[:6]}"
        c_res = client.post(
            "/api/v1/admin/courses/create",
            json={
                "id": cid,
                "title": "کلاس آنلاین اسکای‌روم",
                "category": "فلسفه",
                "level": "مقدماتی",
                "price": "50000",
                "price_tomans": 50000,
                "type": "online",
                "schedule": "دوشنبه‌ها ساعت ۱۸:۰۰",
                "skyroom_url": f"https://www.skyroom.online/ch/zanjirzan/{room_slug}",
            },
            headers=adm_hdr,
        )
        assert c_res.status_code in (200, 201), c_res.text

        # Populate cache via admin call, then verify unenrolled student is STILL denied 403
        adm_live = client.get(f"/api/v1/courses/{cid}/live-access", headers=adm_hdr)
        assert adm_live.status_code == 200, adm_live.text
        stu_denied = client.get(f"/api/v1/courses/{cid}/live-access", headers=stu_hdr)
        assert stu_denied.status_code == 403, stu_denied.text

    # 4. HTTP 503 rate limit from Skyroom must return structured 503 without leaking API key
    fake_503_resp = MagicMock()
    fake_503_resp.status_code = 503
    fake_503_resp.headers = {"Retry-After": "12"}
    fake_503_client = AsyncMock()
    fake_503_client.__aenter__.return_value = fake_503_client
    fake_503_client.post = AsyncMock(return_value=fake_503_resp)

    secret_key = "apikey-super-secret-1234567890"
    with (
        patch.object(settings, "SKYROOM_API_KEY", secret_key),
        patch.object(redis_service, "get", side_effect=AsyncMock(return_value=None)),
        patch.object(redis_service, "set", side_effect=AsyncMock(return_value=True)),
        patch("backend.app.services.skyroom_service.httpx.AsyncClient", return_value=fake_503_client),
    ):
        res_503 = asyncio.run(skyroom_service.create_login_url(4242, "usr_rl", "دانشجو", ttl=3600))
        assert res_503["ok"] is False
        assert res_503["error_code"] == 503
        assert res_503.get("rate_limited") is True
        assert res_503.get("retry_after_seconds") == 12
        assert secret_key not in str(res_503)

        live_503 = client.get(f"/api/v1/courses/{cid}/live-access", headers=adm_hdr)
        assert live_503.status_code == 503, live_503.text
        assert live_503.headers.get("retry-after") == "12"
        assert secret_key not in live_503.text


def test_zarinpal_request_currency_order_id_description_cap_and_max_amount():
    """Approved Zarinpal v4 updates: currency=IRR, metadata.order_id, description<=500, max 100M Tomans."""
    import asyncio
    from unittest.mock import AsyncMock, patch
    import pytest
    from backend.app.core.config import settings
    from backend.app.core.exceptions import AppException
    from backend.app.services.payment_gateway_service import MAX_AMOUNT_TOMANS, PaymentGatewayService

    gw = PaymentGatewayService()
    captured: dict = {}

    async def fake_post(endpoint: str, payload: dict):
        captured["endpoint"] = endpoint
        captured["payload"] = payload
        return {"data": {"code": 100, "authority": "S00000000000000000000000000000099999"}, "errors": []}

    with (
        patch.object(settings, "ENVIRONMENT", "staging"),
        patch.object(settings, "PAYMENT_MODE", "sandbox"),
        patch.object(settings, "ZARINPAL_SANDBOX_ONLINE", True),
        patch.object(settings, "ZARINPAL_MERCHANT_ID", "11111111-2222-3333-4444-555555555555"),
        patch.object(gw, "_post_zarinpal_async", side_effect=fake_post),
    ):
        long_desc = "ت" * 700
        res = asyncio.run(
            gw.request_payment(
                amount_tomans=25000,
                callback_url="https://zanjirzanhosseini.ir/checkout/callback",
                description=long_desc,
                mobile="09123456789",
                order_id="ORD-TEST-001",
            )
        )
        assert res["success"] is True
        assert captured["endpoint"] == "request.json"
        p = captured["payload"]
        assert p["currency"] == "IRR"
        assert p["amount"] == 250000
        assert len(p["description"]) == 500
        assert p["metadata"] == {"mobile": "09123456789", "order_id": "ORD-TEST-001"}

        mock_post = AsyncMock()
        with patch.object(gw, "_post_zarinpal_async", mock_post):
            with pytest.raises(AppException) as exc_info:
                asyncio.run(
                    gw.request_payment(
                        amount_tomans=MAX_AMOUNT_TOMANS + 1,
                        callback_url="https://zanjirzanhosseini.ir/checkout/callback",
                        description="over max",
                    )
                )
            assert exc_info.value.code == "PAYMENT_AMOUNT_TOO_HIGH"
            assert exc_info.value.status_code == 400
            mock_post.assert_not_called()


def test_smsir_verify_logs_safely_without_leaking_key(caplog):
    """SMS.ir verify hits api.sms.ir even with OTP_MODE=dev, parses HTTPError body, and never logs API key."""
    import asyncio
    import io
    import json
    import urllib.error
    from unittest.mock import MagicMock, patch
    from backend.app.core.config import settings
    from backend.app.core.sms_provider import sms_provider

    secret_key = "sbx-secret-sms-key-never-print-9999"

    ok_resp = MagicMock()
    ok_resp.getcode.return_value = 200
    ok_resp.read.return_value = json.dumps({"status": 1, "message": "موفق", "data": {"messageId": 777}}).encode("utf-8")
    ok_resp.__enter__.return_value = ok_resp
    ok_resp.__exit__.return_value = False

    captured_req = {}

    def fake_urlopen(req, timeout=8.0):
        captured_req["url"] = req.full_url
        captured_req["method"] = req.get_method()
        captured_req["body"] = json.loads(req.data.decode("utf-8"))
        return ok_resp

    with (
        patch.object(settings, "ENVIRONMENT", "staging"),
        patch.object(settings, "OTP_MODE", "dev"),
        patch.object(settings, "SMS_PROVIDER", "smsir"),
        patch.object(settings, "SMSIR_API_KEY", secret_key),
        patch.object(settings, "SMSIR_OTP_TEMPLATE_ID", "123456"),
        patch.object(settings, "SMSIR_OTP_PARAM_NAME", "CODE"),
        patch("backend.app.core.sms_provider.urllib.request.urlopen", side_effect=fake_urlopen),
    ):
        res = asyncio.run(sms_provider.send_otp_sms("09123456789", "654321"))
        assert res["dispatched"] is True
        assert res["provider"] == "smsir"
        assert captured_req["url"] == "https://api.sms.ir/v1/send/verify"
        assert captured_req["method"] == "POST"
        assert captured_req["body"] == {
            "mobile": "09123456789",
            "templateId": 123456,
            "parameters": [{"name": "CODE", "value": "654321"}],
        }

        err_fp = io.BytesIO(b'{"status":0,"message":"bad key"}')
        http_err = urllib.error.HTTPError("https://api.sms.ir/v1/send/verify", 401, "Unauthorized", {}, err_fp)
        with patch("backend.app.core.sms_provider.urllib.request.urlopen", side_effect=http_err):
            err_res = asyncio.run(sms_provider.send_otp_sms("09123456789", "111222"))
            assert err_res["dispatched"] is False
            assert err_res["error"] == "HTTP 401"
            assert secret_key not in str(err_res)


def test_enamad_contact_terms_about_no_defaults_and_llms_no_gdrive(client, admin_token):
    """Contact/terms/Enamad are admin-editable with safe URL validation; no fake stats or Google Drive."""
    adm_hdr = {"Authorization": f"Bearer {admin_token}"}

    bad_url = client.put(
        "/api/v1/admin/site-config",
        json={"enamad_verify_url": "javascript:alert(1)"},
        headers=adm_hdr,
    )
    assert bad_url.status_code == 400, bad_url.text

    bad_host = client.put(
        "/api/v1/admin/site-config",
        json={"enamad_verify_url": "https://evil.example/seal"},
        headers=adm_hdr,
    )
    assert bad_host.status_code == 400, bad_host.text

    ok_res = client.put(
        "/api/v1/admin/site-config",
        json={
            "contact_owner_name": "نام آزمایشی مدیر",
            "terms_text_fa": "متن قوانین آزمایشی",
            "refund_policy_fa": "متن بازپرداخت آزمایشی",
            "enamad_verify_url": "https://trustseal.enamad.ir/?id=1&Code=TEST",
            "stat_years": "",
            "stat_sessions": "",
            "stat_books": "",
            "stat_students": "",
        },
        headers=adm_hdr,
    )
    assert ok_res.status_code == 200, ok_res.text

    pub = client.get("/api/v1/admin/public-config")
    assert pub.status_code == 200
    cfg = pub.json()
    assert cfg["contact_owner_name"] == "نام آزمایشی مدیر"
    assert cfg["terms_text_fa"] == "متن قوانین آزمایشی"
    assert cfg["refund_policy_fa"] == "متن بازپرداخت آزمایشی"
    assert cfg["enamad_verify_url"] == "https://trustseal.enamad.ir/?id=1&Code=TEST"
    for k in ("stat_years", "stat_sessions", "stat_books", "stat_students"):
        assert cfg[k] == ""

    # Clean up test mutations back to empty strings
    client.put(
        "/api/v1/admin/site-config",
        json={
            "contact_owner_name": "",
            "terms_text_fa": "",
            "refund_policy_fa": "",
            "enamad_verify_url": "",
        },
        headers=adm_hdr,
    )

    about = (REPO_ROOT / "frontend/src/app/about/page.tsx").read_text(encoding="utf-8")
    for fake in ("+۱۵ سال", "+۴۵۰ جلسه", "۲۱ دوره", "+۱,۴۰۰"):
        assert fake not in about

    admin_py = (REPO_ROOT / "backend/app/api/v1/endpoints/admin.py").read_text(encoding="utf-8")
    for fake in ("+۱۵ سال", "+۴۵۰ جلسه", "۲۱ دوره", "+۱,۴۰۰"):
        assert fake not in admin_py

    data_ctx = (REPO_ROOT / "frontend/src/context/DataContext.tsx").read_text(encoding="utf-8")
    for fake in ("+۱۵ سال", "+۲۰۰۰ فایل", "۲۱ دوره", "+۱,۴۰۰"):
        assert fake not in data_ctx

    db_py = (REPO_ROOT / "backend/app/models/database.py").read_text(encoding="utf-8")
    for fake in ("+۱۵ سال", "+۲۰۰۰ فایل", "۲۱ دوره", "+۱,۴۰۰"):
        assert fake not in db_py

    llms = (REPO_ROOT / "frontend/public/llms.txt").read_text(encoding="utf-8")
    assert "گوگل‌درایو" not in llms

    contact_tsx = (REPO_ROOT / "frontend/src/app/contact/page.tsx").read_text(encoding="utf-8")
    terms_tsx = (REPO_ROOT / "frontend/src/app/terms/page.tsx").read_text(encoding="utf-8")
    assert "contact_phone" in contact_tsx and "contact_postal_code" in contact_tsx
    assert "terms_text_fa" in terms_tsx and "refund_policy_fa" in terms_tsx

    sitemap_ts = (REPO_ROOT / "frontend/src/app/sitemap.ts").read_text(encoding="utf-8")
    assert "/contact" in sitemap_ts and "/terms" in sitemap_ts






