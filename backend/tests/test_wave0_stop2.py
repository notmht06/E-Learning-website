# -*- coding: utf-8 -*-
"""Wave 0 Stop 2 regression tests: Items 8-11 and PyJWT migration."""
import asyncio
import uuid

from backend.tests.auth_helpers import register_and_verify_student


def _unique_phone(prefix="0915"):
    return f"{prefix}{uuid.uuid4().int % 10000000:07d}"


def test_item8_order_tracking_requires_owner_db_ssot_and_no_fake_barcode(client, admin_token):
    """Item 8: orders/create emits no fake barcode; orders/track reads DB only and enforces 401/403/404."""
    from backend.app.services.order_service import order_service

    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Register two distinct students
    p1, p2 = _unique_phone("0914"), _unique_phone("0916")
    r1 = register_and_verify_student(client, "خریدار اول", p1, "StrongPass#123")
    r2 = register_and_verify_student(client, "کاربر دیگر", p2, "StrongPass#123")
    assert r1.status_code == 200 and r2.status_code == 200
    h1 = {"Authorization": f"Bearer {r1.json()['access_token']}"}
    h2 = {"Authorization": f"Bearer {r2.json()['access_token']}"}

    # Physical book order must NOT contain a fabricated 24-digit barcode
    create_res = client.post(
        "/api/v1/orders/create",
        headers=h1,
        json={
            "items": [
                {
                    "item_id": "book-ishraq-1",
                    "item_type": "book_print",
                    "title": "نور و شهود در حکمت اشراق",
                    "price": 0,
                    "quantity": 1,
                }
            ],
            "shipping_address": "قم، بلوار امین",
            "postal_code": "3713612345",
            "recipient_name": "خریدار اول",
            "recipient_phone": p1,
        },
    )
    assert create_res.status_code == 200, create_res.text
    odata = create_res.json()
    assert odata["postal_barcode_24digit"] is None
    tracking_num = odata["tracking_number"]
    order_id = odata["order_id"]

    # Wipe in-memory cache to prove tracking strictly reads from database
    order_service.orders.clear()

    # 1. Anonymous request -> 401
    assert client.get(f"/api/v1/orders/track/{tracking_num}").status_code == 401
    # 2. Other user -> 403
    assert client.get(f"/api/v1/orders/track/{tracking_num}", headers=h2).status_code == 403
    # 3. Unknown tracking code -> 404 (never simulated Tehran Meraj hub!)
    fake_res = client.get("/api/v1/orders/track/999999999999999999999999", headers=h1)
    assert fake_res.status_code == 404
    assert "Meraj" not in fake_res.text and "in_transit" not in fake_res.text
    # 4. Owner -> 200 from DB
    own_res = client.get(f"/api/v1/orders/track/{tracking_num}", headers=h1)
    assert own_res.status_code == 200, own_res.text
    assert own_res.json()["order_id"] == order_id
    assert own_res.json()["postal_barcode_24digit"] is None

    # 5. Admin sets a real barcode -> owner & admin can track by real barcode; other user still gets 403
    real_barcode = "123456789012345678901234"
    upd = client.put(
        f"/api/v1/admin/orders/{order_id}/status",
        headers=admin_headers,
        json={"new_status": "shipped", "postal_barcode_24digit": real_barcode},
    )
    assert upd.status_code == 200, upd.text
    assert client.get(f"/api/v1/orders/track/{real_barcode}", headers=h1).status_code == 200
    assert client.get(f"/api/v1/orders/track/{real_barcode}", headers=admin_headers).status_code == 200
    assert client.get(f"/api/v1/orders/track/{real_barcode}", headers=h2).status_code == 403


def test_item9_upload_magic_bytes_rejects_svg_html_and_serves_nosniff(client, admin_token, student_token):
    """Item 9: content-based MIME sniffing rejects SVG/HTML/mismatch, allows valid media/PDF, serves nosniff/CSP."""
    from pathlib import Path
    from backend.app.services.storage_service import storage_service

    h_admin = {"Authorization": f"Bearer {admin_token}"}
    h_stu = {"Authorization": f"Bearer {student_token}"}

    # 1. Unsafe payloads MUST be rejected (even with spoofed extension & Content-Type)
    svg_payload = b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"></svg>'
    html_payload = b"<!DOCTYPE html><html><script>alert(document.domain)</script></html>"
    for fname, payload, ctype in (
        ("evil.svg", svg_payload, "image/svg+xml"),
        ("evil.jpg", svg_payload, "image/jpeg"),
        ("evil.png", html_payload, "image/png"),
        ("evil.pdf", html_payload, "application/pdf"),
        ("evil.mp4", html_payload, "video/mp4"),
        ("mismatch.jpg", b"%PDF-1.4\nhello", "image/jpeg"),
        ("mismatch.mp4", b"\xff\xd8\xff\xe0jpg", "video/mp4"),
    ):
        res = client.post("/api/v1/admin/upload", headers=h_admin, files={"file": (fname, payload, ctype)})
        assert res.status_code == 400, f"{fname} should be rejected with 400, got {res.status_code}: {res.text}"

    # Avatar endpoint also rejects SVG/HTML disguised as .jpg
    assert client.post("/api/v1/auth/avatar", headers=h_stu, files={"file": ("xss.jpg", html_payload, "image/jpeg")}).status_code == 400
    assert client.post("/api/v1/auth/avatar", headers=h_stu, files={"file": ("xss.jpg", svg_payload, "image/jpeg")}).status_code == 400

    # 2. Valid media/image/PDF pass even if client claims text/html; server overrides Content-Type
    created_keys = []
    try:
        for fname, payload, expected_mime, is_pub in (
            ("cover.jpg", b"\xff\xd8\xff\xe0" + b"\x00" * 32, "image/jpeg", True),
            ("cover.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 32, "image/png", True),
            ("cover.webp", b"RIFF\x24\x00\x00\x00WEBP" + b"\x00" * 24, "image/webp", True),
            ("audio.mp3", b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\x00" * 32, "audio/mpeg", False),
            ("audio.wav", b"RIFF\x24\x00\x00\x00WAVE" + b"\x00" * 24, "audio/wav", False),
            ("video.mp4", b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 32, "video/mp4", False),
            ("video.webm", b"\x1a\x45\xdf\xa3" + b"\x00" * 32, "video/webm", False),
            ("handout.pdf", b"%PDF-1.4\n%test\n", "application/pdf", True),
        ):
            res = client.post(
                "/api/v1/admin/upload",
                headers=h_admin,
                files={"file": (fname, payload, "text/html")},
                data={"public": "true" if is_pub else "false"},
            )
            assert res.status_code == 200, f"Valid {fname} failed: {res.status_code} {res.text}"
            body = res.json()
            assert body["content_type"] == expected_mime
            created_keys.append(body["object_key"])
            if is_pub and fname in ("cover.jpg", "handout.pdf"):
                served = client.get(f"/static/uploads/{body['object_key']}")
                assert served.status_code == 200, served.text
                assert served.headers.get("x-content-type-options") == "nosniff"
                assert "sandbox" in served.headers.get("content-security-policy", "")
                if fname.endswith(".pdf"):
                    assert served.headers.get("content-disposition") == "attachment"

        # 3. Pre-existing unsafe files in static/uploads/public/ are blocked with 403
        pub_dir = Path(storage_service.local_upload_dir) / "public"
        pub_dir.mkdir(parents=True, exist_ok=True)
        for bad_name in ("legacy_test_xss.svg", "legacy_test_xss.html"):
            bad_path = pub_dir / bad_name
            bad_path.write_bytes(svg_payload if bad_name.endswith(".svg") else html_payload)
            try:
                blocked = client.get(f"/static/uploads/public/{bad_name}")
                assert blocked.status_code == 403, f"Legacy {bad_name} was served: {blocked.status_code}"
            finally:
                bad_path.unlink(missing_ok=True)
    finally:
        for key in created_keys:
            storage_service.delete_file(key)


def test_item10_skyroom_links_hidden_from_public_and_masked_in_logs(client, student_token, admin_token):
    """Item 10: no skyroom URL in public endpoints, config, or frontend seed; enrolled-only ticket; key masked in errors."""
    from pathlib import Path
    from unittest.mock import patch
    from backend.app.core.config import settings
    from backend.app.services.skyroom_service import skyroom_service

    # 1. Public course/lecture/config responses must NOT contain skyroom_url or skyroom.online
    for ep in ("/api/v1/courses/", "/api/v1/lectures/", "/api/v1/admin/public-config", "/api/v1/courses/site-config"):
        r = client.get(ep)
        assert r.status_code == 200, f"{ep} returned {r.status_code}: {r.text}"
        assert "skyroom_url" not in r.text, f"Leaked skyroom_url in {ep}"
        assert "skyroom_default_url" not in r.text, f"Leaked skyroom_default_url in {ep}"
        assert "skyroom.online" not in r.text, f"Leaked skyroom.online URL in {ep}"

    # 2. Single public course detail has has_live_room boolean, no skyroom_url
    online_id = "course-online-sadra-ishraq"
    detail = client.get(f"/api/v1/courses/{online_id}")
    assert detail.status_code == 200, detail.text
    assert "skyroom_url" not in detail.json()
    assert detail.json().get("has_live_room") is True

    # 3. Frontend seed & DataContext must not contain hardcoded skyroom.online URLs
    assert "skyroom.online" not in Path("frontend/src/lib/data.ts").read_text(encoding="utf-8")
    assert "skyroom.online" not in Path("frontend/src/context/DataContext.tsx").read_text(encoding="utf-8")
    assert "skyroom.online" not in Path("frontend/src/components/dashboard/OnlineClassesCalendarCard.tsx").read_text(encoding="utf-8")

    # 4. Unauthenticated -> 401; unenrolled student -> 403; enrolled/admin -> 200 (fails closed in prod on Skyroom error)
    assert client.get(f"/api/v1/courses/{online_id}/live-access").status_code == 401
    h_stu = {"Authorization": f"Bearer {student_token}"}
    h_adm = {"Authorization": f"Bearer {admin_token}"}
    assert client.get(f"/api/v1/courses/{online_id}/live-access", headers=h_stu).status_code == 403

    adm_ticket = client.get(f"/api/v1/courses/{online_id}/live-access", headers=h_adm)
    assert adm_ticket.status_code == 200, adm_ticket.text
    assert "skyroom_url" in adm_ticket.json()

    # Production fail-closed when Skyroom API fails
    async def _fail_skyroom(*_a, **_kw):
        return {"ok": False, "error_code": 500, "error_message": "boom"}

    with (
        patch.object(settings, "ENVIRONMENT", "production"),
        patch.object(settings, "SKYROOM_API_KEY", "super-secret-skyroom-key-123456"),
        patch.object(skyroom_service, "create_login_url", side_effect=_fail_skyroom),
    ):
        fail_res = client.get(f"/api/v1/courses/{online_id}/live-access", headers=h_adm)
        assert fail_res.status_code == 503, fail_res.text

    # 5. API key masking in SkyroomService error formatter
    with patch.object(settings, "SKYROOM_API_KEY", "sk_live_SECRET_987654321"):
        masked = skyroom_service._mask_secret("Request failed for https://www.skyroom.online/skyroom/api/sk_live_SECRET_987654321")
        assert "sk_live_SECRET_987654321" not in masked
        assert "[REDACTED]" in masked


def test_item11_ai_stt_concurrency_limits_audio_size_and_nonblocking_thread(client, student_token, monkeypatch):
    """Item 11: AI/STT concurrency capped (429), audio payload capped (413), history capped (422), offloaded from event loop."""
    import base64
    import threading
    import time
    from unittest.mock import patch
    import httpx
    from backend.app.api.v1.endpoints import ai as ai_ep
    from backend.app.core.config import settings
    from backend.app.main import app
    from backend.app.services import langgraph_tutor

    monkeypatch.setattr(settings, "AI_FEATURES_ENABLED", True)
    h_stu = {"Authorization": f"Bearer {student_token}"}

    # 1. Oversized audio payload rejected with 413
    with patch.object(settings, "STT_MAX_AUDIO_BYTES", 2048):
        oversized_b64 = base64.b64encode(b"\x00" * 4096).decode("ascii")
        res_big = client.post("/api/v1/ai/transcribe", headers=h_stu, json={"audio_base64": oversized_b64})
        assert res_big.status_code == 413, res_big.text

    # 2. Oversized history list rejected with 422
    too_many_msgs = [{"role": "user", "content": "hi"} for _ in range(25)]
    assert client.post("/api/v1/ai/chat", headers=h_stu, json={"message": "سلام", "history": too_many_msgs}).status_code == 422

    # 3. AI concurrency limit returns 429 immediately when saturated, and releases afterwards
    assert ai_ep._acquire_concurrency_slot("ai") is True
    try:
        with patch.object(settings, "AI_MAX_CONCURRENCY", 1):
            r_chat_429 = client.post("/api/v1/ai/chat", headers=h_stu, json={"message": "اصالت وجود چیست؟"})
            assert r_chat_429.status_code == 429, r_chat_429.text
            r_stream_429 = client.post("/api/v1/ai/chat/stream", headers=h_stu, json={"message": "اصالت وجود چیست؟"})
            assert r_stream_429.status_code == 429, r_stream_429.text
    finally:
        ai_ep._release_concurrency_slot("ai")

    # 4. STT concurrency limit returns 429 immediately when saturated
    assert ai_ep._acquire_concurrency_slot("stt") is True
    try:
        with patch.object(settings, "STT_MAX_CONCURRENCY", 1):
            small_b64 = base64.b64encode(b"\x00" * 100).decode("ascii")
            r_stt_429 = client.post("/api/v1/ai/transcribe", headers=h_stu, json={"audio_base64": small_b64})
            assert r_stt_429.status_code == 429, r_stt_429.text
    finally:
        ai_ep._release_concurrency_slot("stt")

    # 5. Confirm run_agentic_chat runs off the asyncio event loop thread (non-blocking)
    loop_thread_id = []
    worker_thread_id = []

    def _fake_agentic(**_kw):
        worker_thread_id.append(threading.get_ident())
        time.sleep(0.02)
        return {
            "final_reply": "پاسخ آزمونی",
            "citations": [],
            "suggested_followups": [],
            "scholar_identity": "حجت الاسلام دکتر زنجیرزن حسینی",
            "mode": "standard",
            "agent_trace": [],
        }

    async def _call_chat():
        loop_thread_id.append(threading.get_ident())
        with patch.object(langgraph_tutor, "run_agentic_chat", side_effect=_fake_agentic):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
                r = await ac.post(
                    "/api/v1/ai/chat",
                    headers=h_stu,
                    json={"message": "پرسش آزمایشی", "course_id": "course-ishraq"},
                )
                assert r.status_code == 200, r.text

    asyncio.run(_call_chat())
    assert loop_thread_id and worker_thread_id
    assert loop_thread_id[0] != worker_thread_id[0], "run_agentic_chat blocked the asyncio event loop thread!"


def test_pyjwt_explicit_algorithm_rejects_tampered_expired_and_alg_none():
    """PyJWT migration: valid HS256 token passes; tampered, expired, missing-exp, and alg=none are rejected."""
    import base64
    import json
    import time
    import jwt
    from backend.app.core.config import settings
    from backend.app.core.security import create_access_token, decode_access_token

    # 1. Valid token round-trips
    valid_tok = create_access_token({"sub": "usr-test", "role": "student", "jti": "jti-1"}, expires_delta_minutes=5)
    claims = decode_access_token(valid_tok)
    assert claims is not None
    assert claims["sub"] == "usr-test"
    assert claims["role"] == "student"

    # 2. Tampered signature / payload rejected
    header_b64, payload_b64, sig_b64 = valid_tok.split(".")
    forged_payload = base64.urlsafe_b64encode(
        json.dumps({"sub": "adm-001", "role": "admin", "exp": int(time.time()) + 3600}).encode()
    ).decode().rstrip("=")
    assert decode_access_token(f"{header_b64}.{forged_payload}.{sig_b64}") is None
    assert decode_access_token(f"{header_b64}.{payload_b64}.tamperedsignature") is None

    # 3. Expired token rejected
    expired_tok = create_access_token({"sub": "usr-test", "role": "student"}, expires_delta_minutes=-1)
    assert decode_access_token(expired_tok) is None

    # 4. Token missing 'exp' claim rejected
    no_exp_tok = jwt.encode({"sub": "usr-test", "role": "student"}, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    assert decode_access_token(no_exp_tok) is None

    # 5. alg=none token rejected (both unsigned and forged)
    none_header = base64.urlsafe_b64encode(json.dumps({"alg": "none", "typ": "JWT"}).encode()).decode().rstrip("=")
    none_payload = base64.urlsafe_b64encode(
        json.dumps({"sub": "adm-001", "role": "admin", "exp": int(time.time()) + 3600}).encode()
    ).decode().rstrip("=")
    assert decode_access_token(f"{none_header}.{none_payload}.") is None
    assert decode_access_token(f"{none_header}.{none_payload}.fakesig") is None

    # 6. Wrong algorithm (HS384 when server expects HS256) rejected
    hs384_tok = jwt.encode(
        {"sub": "adm-001", "role": "admin", "exp": int(time.time()) + 3600},
        settings.SECRET_KEY,
        algorithm="HS384",
    )
    assert decode_access_token(hs384_tok) is None


def test_alembic_normalize_sync_url_uses_psycopg2():
    """Ensure bare postgresql:// URLs normalize to psycopg2 for SQLAlchemy 2.1 compatibility."""
    import ast
    from pathlib import Path

    env_path = Path(__file__).resolve().parent.parent / "alembic" / "env.py"
    tree = ast.parse(env_path.read_text(encoding="utf-8"))
    func_node = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_normalize_sync_url"
    )
    ns: dict = {}
    exec(compile(ast.Module(body=[func_node], type_ignores=[]), str(env_path), "exec"), ns)
    normalize = ns["_normalize_sync_url"]

    assert normalize("postgresql://u:p@db:5432/app") == "postgresql+psycopg2://u:p@db:5432/app"
    assert normalize("postgresql+asyncpg://u:p@db:5432/app") == "postgresql+psycopg2://u:p@db:5432/app"
    assert normalize("postgres://u:p@db:5432/app") == "postgresql+psycopg2://u:p@db:5432/app"
    assert normalize("postgresql+psycopg://u:p@db:5432/app") == "postgresql+psycopg://u:p@db:5432/app"
    assert normalize("sqlite+aiosqlite:///./app.db") == "sqlite:///./app.db"





