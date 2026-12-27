# -*- coding: utf-8 -*-
"""Wave 1 Item 6 (S-06) regression tests: DB-only coupons and atomic reservation at /payment/init."""
import asyncio
import sqlite3
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

from alembic import command
from alembic.config import Config
from sqlalchemy import select

from backend.app.api.v1.endpoints.payment import (
    _mark_tx_failed_conditional,
    _process_order_paid_and_enroll,
)
from backend.app.core.security import hash_password
from backend.app.models.database import async_session
from backend.app.models.models import (
    Coupon,
    CouponReservation,
    Course,
    Order,
    PaymentTransaction,
    User,
)
from backend.app.services.payment_gateway_service import payment_gateway


def _make_student(client):
    phone = f"0917{uuid.uuid4().int % 10_000_000:07d}"
    pw = "CouponStu!123"
    uid = f"usr-cp-{uuid.uuid4().hex[:8]}"

    async def _seed():
        async with async_session() as db:
            db.add(
                User(
                    id=uid,
                    mobile=phone,
                    full_name="دانشجوی آزمون تخفیف",
                    role="student",
                    is_active=True,
                    hashed_password=hash_password(pw),
                )
            )
            await db.commit()

    asyncio.run(_seed())
    tok = client.post("/api/v1/auth/login", json={"phone": phone, "password": pw}).json()["access_token"]
    return uid, tok


def _create_paid_course(client, admin_token, price_tomans: int = 100000) -> str:
    cid = f"course-cp-{uuid.uuid4().hex[:6]}"
    adm_hdr = {"Authorization": f"Bearer {admin_token}"}
    res = client.post(
        "/api/v1/admin/courses/create",
        json={
            "id": cid,
            "title": "دوره آزمون کوپن",
            "category": "فلسفه",
            "level": "مقدماتی",
            "price": f"{price_tomans} تومان",
            "price_tomans": price_tomans,
            "type": "offline",
        },
        headers=adm_hdr,
    )
    assert res.status_code in (200, 201), res.text
    return res.json().get("course", {}).get("id") or res.json().get("id") or cid


def test_no_fake_seeded_coupons_and_admin_db_crud(client, admin_token):
    from backend.tests.wave1_test_helpers import delete_coupon_db
    for fake_code in ("HEKMAT1403", "TALABE50", "ZANJIRZAN20"):
        delete_coupon_db(fake_code)
    for fake_code in ("HEKMAT1403", "TALABE50", "ZANJIRZAN20"):
        r = client.post("/api/v1/coupons/validate", json={"code": fake_code, "cart_total": 100000})
        assert r.status_code == 400, f"Fake coupon {fake_code} should not exist: {r.text}"

    adm_hdr = {"Authorization": f"Bearer {admin_token}"}
    code = f"DBONLY{uuid.uuid4().hex[:5].upper()}"
    created = client.post(
        "/api/v1/admin/coupons",
        json={"code": code, "discount_percent": 30, "max_uses": 5, "is_active": True},
        headers=adm_hdr,
    )
    assert created.status_code == 200, created.text
    assert created.json()["coupon"]["reserved_count"] == 0
    assert created.json()["coupon"]["expires_at"] is None

    val = client.post("/api/v1/coupons/validate", json={"code": code, "cart_total": 100000})
    assert val.status_code == 200, val.text
    assert val.json()["discount_amount"] == 30000

    toggled = client.put(f"/api/v1/admin/coupons/{code}/toggle", headers=adm_hdr)
    assert toggled.status_code == 200
    assert toggled.json()["is_active"] is False
    assert client.post("/api/v1/coupons/validate", json={"code": code, "cart_total": 100000}).status_code == 400

    deleted = client.delete(f"/api/v1/admin/coupons/{code}", headers=adm_hdr)
    assert deleted.status_code == 200
    assert client.post("/api/v1/coupons/validate", json={"code": code, "cart_total": 100000}).status_code == 400


def test_coupon_atomic_reservation_lifecycle_and_gateway_guard(client, admin_token):
    adm_hdr = {"Authorization": f"Bearer {admin_token}"}
    cid = _create_paid_course(client, admin_token, price_tomans=100000)
    _, tok_a = _make_student(client)
    _, tok_b = _make_student(client)
    hdr_a = {"Authorization": f"Bearer {tok_a}"}
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    code = f"ONCE{uuid.uuid4().hex[:5].upper()}"
    r_c = client.post(
        "/api/v1/admin/coupons",
        json={"code": code, "discount_percent": 50, "max_uses": 1, "is_active": True},
        headers=adm_hdr,
    )
    assert r_c.status_code == 200, r_c.text

    def _create_order(hdr):
        resp = client.post(
            "/api/v1/orders/create",
            json={
                "items": [{"item_id": cid, "item_type": "course", "title": "دوره آزمون کوپن", "price": 100000, "quantity": 1}],
                "coupon_code": code,
            },
            headers=hdr,
        )
        assert resp.status_code == 200, resp.text
        return resp.json()["order_id"]

    order_a = _create_order(hdr_a)
    order_b = _create_order(hdr_b)

    # Order creation must NOT consume used_count or reserved_count
    async def _get_coupon():
        async with async_session() as db:
            return (await db.execute(select(Coupon).where(Coupon.code == code))).scalar_one()

    c = asyncio.run(_get_coupon())
    assert c.used_count == 0
    assert c.reserved_count == 0

    auth_a = f"A000000000000000000000000000{uuid.uuid4().hex[:8]}"
    auth_b = f"A000000000000000000000000000{uuid.uuid4().hex[:8]}"
    mock_req = AsyncMock(
        side_effect=[
            {"payment_token": auth_a, "gateway_redirect_url": f"https://sandbox.zarinpal.com/pg/StartPay/{auth_a}"},
            {"payment_token": auth_b, "gateway_redirect_url": f"https://sandbox.zarinpal.com/pg/StartPay/{auth_b}"},
        ]
    )

    with patch.object(payment_gateway, "request_payment", mock_req):
        init_a = client.post(
            "/api/v1/payment/init",
            json={"order_id": order_a, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
            headers=hdr_a,
        )
        assert init_a.status_code == 200, init_a.text
        assert mock_req.call_count == 1

        # Second order MUST fail BEFORE calling payment_gateway.request_payment
        init_b = client.post(
            "/api/v1/payment/init",
            json={"order_id": order_b, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
            headers=hdr_b,
        )
        assert init_b.status_code == 400, init_b.text
        assert mock_req.call_count == 1  # Gateway NOT called when coupon capacity is reserved!

        c = asyncio.run(_get_coupon())
        assert c.used_count == 0
        assert c.reserved_count == 1

        # Indeterminate status (verifying / needs_reconciliation) must NOT release reservation
        async def _mark_verifying_and_fail_attempt():
            async with async_session() as db:
                tx = (
                    await db.execute(select(PaymentTransaction).where(PaymentTransaction.authority == auth_a))
                ).scalar_one()
                tx.status = "needs_reconciliation"
                await db.commit()
                # Attempting conditional fail expecting pending must not match
                changed = await _mark_tx_failed_conditional(
                    db,
                    authority=auth_a,
                    expected_status="verifying",
                    lease_token="lease-test-1",
                    gateway_status="NOK",
                    last_error="indeterminate",
                )
                assert changed is False

        asyncio.run(_mark_verifying_and_fail_attempt())
        c = asyncio.run(_get_coupon())
        assert c.reserved_count == 1

        # Definite failure releases reservation so order B can now reserve & hit gateway
        async def _mark_definite_fail():
            async with async_session() as db:
                tx = (
                    await db.execute(select(PaymentTransaction).where(PaymentTransaction.authority == auth_a))
                ).scalar_one()
                tx.status = "verifying"
                tx.lease_token = "lease-test-1"
                await db.commit()
                changed = await _mark_tx_failed_conditional(
                    db,
                    authority=auth_a,
                    expected_status="verifying",
                    lease_token="lease-test-1",
                    gateway_status="DEFINITE_FAIL",
                    last_error="cancelled",
                )
                assert changed is True

        asyncio.run(_mark_definite_fail())
        c = asyncio.run(_get_coupon())
        assert c.used_count == 0
        assert c.reserved_count == 0

        init_b2 = client.post(
            "/api/v1/payment/init",
            json={"order_id": order_b, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
            headers=hdr_b,
        )
        assert init_b2.status_code == 200, init_b2.text
        assert mock_req.call_count == 2

    # Settlement commits reservation: used_count=1, reserved_count=0
    async def _settle_b():
        async with async_session() as db:
            res_row = (
                await db.execute(select(CouponReservation).where(CouponReservation.order_id == order_b))
            ).scalar_one()
            assert res_row.status == "reserved"
            assert res_row.authority == auth_b
            order_obj = (await db.execute(select(Order).where(Order.id == order_b))).scalar_one()
            await _process_order_paid_and_enroll(
                db,
                order_b,
                order_obj.user_id,
                commit=True,
                locked_order=None,
                paid_amount=int(order_obj.total_amount),
                authority=auth_b,
            )

    asyncio.run(_settle_b())
    c = asyncio.run(_get_coupon())
    assert c.used_count == 1
    assert c.reserved_count == 0


def test_free_order_100_percent_coupon_enforces_max_uses(client, admin_token):
    adm_hdr = {"Authorization": f"Bearer {admin_token}"}
    cid = _create_paid_course(client, admin_token, price_tomans=50000)
    _, tok_a = _make_student(client)
    _, tok_b = _make_student(client)
    hdr_a = {"Authorization": f"Bearer {tok_a}"}
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    code = f"FREE{uuid.uuid4().hex[:5].upper()}"
    assert client.post(
        "/api/v1/admin/coupons",
        json={"code": code, "discount_percent": 100, "max_uses": 1, "is_active": True},
        headers=adm_hdr,
    ).status_code == 200

    o1 = client.post(
        "/api/v1/orders/create",
        json={
            "items": [{"item_id": cid, "item_type": "course", "title": "دوره آزمون کوپن", "price": 50000, "quantity": 1}],
            "coupon_code": code,
        },
        headers=hdr_a,
    ).json()["order_id"]
    o2 = client.post(
        "/api/v1/orders/create",
        json={
            "items": [{"item_id": cid, "item_type": "course", "title": "دوره آزمون کوپن", "price": 50000, "quantity": 1}],
            "coupon_code": code,
        },
        headers=hdr_b,
    ).json()["order_id"]

    p1 = client.post(
        "/api/v1/payment/init",
        json={"order_id": o1, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
        headers=hdr_a,
    )
    assert p1.status_code == 200, p1.text

    p2 = client.post(
        "/api/v1/payment/init",
        json={"order_id": o2, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
        headers=hdr_b,
    )
    assert p2.status_code == 400, p2.text


def test_alembic_0008_coupon_reservations_backfills_null_used_count(tmp_path):
    db_file = tmp_path / "mig_0008.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    ini_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    cfg = Config(str(ini_path))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "0007_cert_unique")

    con = sqlite3.connect(str(db_file))
    con.execute(
        "INSERT INTO coupons (code, discount_percent, max_uses, used_count, is_active) VALUES (?, ?, ?, NULL, 1)",
        ("LEGACY1", 20, 10),
    )
    con.commit()
    con.close()

    command.upgrade(cfg, "0008_coupon_reservations")

    con = sqlite3.connect(str(db_file))
    row = con.execute("SELECT used_count, reserved_count FROM coupons WHERE code = 'LEGACY1'").fetchone()
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    con.close()

    assert row == (0, 0)
    assert "coupon_reservations" in tables
