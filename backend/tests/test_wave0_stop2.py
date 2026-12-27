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

