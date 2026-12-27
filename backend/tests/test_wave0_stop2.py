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
