# -*- coding: utf-8 -*-
"""Wave 0 regression tests for Zarinpal v4 API alignment (Item 4) and payment integrity (Item 5)."""
import asyncio
from unittest.mock import patch

import httpx
import pytest

from backend.app.core.config import settings
from backend.app.core.exceptions import AppException
from backend.app.services.payment_gateway_service import PaymentGatewayService


def test_zarinpal_v4_uses_card_pan_not_64char_card_hash_and_official_urls():
    """Verifies Zarinpal v4 endpoints, omitted empty metadata, and card_pan mapping (never 64-char card_hash)."""
    gw = PaymentGatewayService()
    captured = []

    class DummyResponse:
        def __init__(self, status_code, body, url):
            self.status_code = status_code
            self._body = body
            self.request = httpx.Request("POST", url)

        def json(self):
            return self._body

    async def fake_post(self_client, url, json=None, headers=None):
        captured.append({"url": str(url), "json": json, "headers": headers})
        if str(url).endswith("/request.json"):
            return DummyResponse(
                200,
                {"data": {"code": 100, "authority": "A0000000000000000000000000000wwOGYpd"}, "errors": []},
                str(url),
            )
        return DummyResponse(
            200,
            {
                "data": {
                    "code": 100,
                    "ref_id": 201928374,
                    "card_pan": "502229******5995",
                    "card_hash": "a" * 64,
                },
                "errors": [],
            },
            str(url),
        )

    async def _run():
        with (
            patch.object(settings, "ENVIRONMENT", "production"),
            patch.object(settings, "PAYMENT_MODE", "production"),
            patch.object(settings, "ZARINPAL_MERCHANT_ID", "11111111-2222-3333-4444-555555555555"),
            patch.object(httpx.AsyncClient, "post", new=fake_post),
        ):
            req_res = await gw.request_payment(
                amount_tomans=50000,
                callback_url="https://zanjirzan.ir/checkout/verify",
                description="تست خرید دوره",
                mobile="",
            )
            assert req_res["payment_token"] == "A0000000000000000000000000000wwOGYpd"
            assert req_res["gateway_redirect_url"] == (
                "https://payment.zarinpal.com/pg/StartPay/A0000000000000000000000000000wwOGYpd"
            )
            assert captured[0]["url"] == "https://payment.zarinpal.com/pg/v4/payment/request.json"
            assert captured[0]["json"]["amount"] == 500000
            assert "metadata" not in captured[0]["json"]

            ver_res = await gw.verify_payment(
                authority="A0000000000000000000000000000wwOGYpd",
                amount_tomans=50000,
            )
            assert captured[1]["url"] == "https://payment.zarinpal.com/pg/v4/payment/verify.json"
            assert ver_res["success"] is True
            assert ver_res["reference_id"] == "201928374"
            assert ver_res["card_mask"] == "502229******5995"
            assert len(ver_res["card_mask"]) <= 50
            assert ver_res["card_mask"] != "a" * 64

    asyncio.run(_run())


def test_zarinpal_v4_4xx_and_list_data_are_not_retried_and_min_amount_enforced():
    """Verifies HTTP 4xx is non-retryable, 'data': [] doesn't crash, sandbox URL works, and <1,000T rejected."""
    gw = PaymentGatewayService()
    calls = []

    class DummyResponse:
        def __init__(self, status_code, body, url):
            self.status_code = status_code
            self._body = body
            self.request = httpx.Request("POST", url)

        def json(self):
            return self._body

    async def fake_post_list_error(self_client, url, json=None, headers=None):
        calls.append(str(url))
        if str(url).endswith("/request.json"):
            return DummyResponse(200, {"data": [], "errors": {"code": -9, "message": "Validation error"}}, str(url))
        return DummyResponse(422, {"data": [], "errors": {"code": -51, "message": "Session is not active"}}, str(url))

    async def fake_post_500(self_client, url, json=None, headers=None):
        return DummyResponse(503, {"error": "unavailable"}, str(url))

    async def _run():
        with (
            patch.object(settings, "ENVIRONMENT", "development"),
            patch.object(settings, "PAYMENT_MODE", "sandbox"),
            patch.object(settings, "ZARINPAL_SANDBOX_ONLINE", True),
            patch.object(settings, "ZARINPAL_MERCHANT_ID", "11111111-2222-3333-4444-555555555555"),
            patch.object(httpx.AsyncClient, "post", new=fake_post_list_error),
        ):
            assert gw.api_base_url == "https://sandbox.zarinpal.com/pg/v4/payment"
            assert gw.build_start_pay_url("S00000000000000000000000000000001234", "https://zanjirzan.ir/cb").startswith(
                "https://sandbox.zarinpal.com/pg/StartPay/S"
            )

            with pytest.raises(AppException) as low_exc:
                await gw.request_payment(500, "https://zanjirzan.ir/cb", "کمتر از حداقل")
            assert low_exc.value.code == "PAYMENT_AMOUNT_TOO_LOW"
            assert low_exc.value.status_code == 400

            with pytest.raises(AppException) as req_exc:
                await gw.request_payment(10000, "https://zanjirzan.ir/cb", "خطای ساختار")
            assert req_exc.value.code == "PAYMENT_GATEWAY_REJECTED"
            assert calls[-1] == "https://sandbox.zarinpal.com/pg/v4/payment/request.json"

            # HTTP 422 on verify must NOT raise retryable network exception
            ver_422 = await gw.verify_payment("S00000000000000000000000000000001234", 10000)
            assert ver_422["success"] is False
            assert ver_422["card_mask"] == ""

        # HTTP 5xx on verify MUST raise retryable HTTPError
        with (
            patch.object(settings, "ENVIRONMENT", "production"),
            patch.object(settings, "PAYMENT_MODE", "production"),
            patch.object(settings, "ZARINPAL_MERCHANT_ID", "11111111-2222-3333-4444-555555555555"),
            patch.object(httpx.AsyncClient, "post", new=fake_post_500),
        ):
            with pytest.raises(httpx.HTTPStatusError):
                await gw.verify_payment("A0000000000000000000000000000wwOGYpd", 10000)

    asyncio.run(_run())


def _create_paid_book_order(client, headers):
    res = client.post(
        "/api/v1/orders/create",
        headers=headers,
        json={
            "items": [
                {
                    "item_id": "book-ishraq-1",
                    "item_type": "book_digital",
                    "title": "شرح حکمت اشراق",
                    "price": 1,
                    "quantity": 1,
                }
            ],
            "recipient_name": "دانش‌پژوه آزمون پرداخت",
            "recipient_phone": "09123456789",
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["total_amount"] > 0
    return data["order_id"], int(data["total_amount"])


def _create_paid_course_and_order(client, admin_headers, student_headers, price_tomans=180000):
    import uuid

    slug = f"course-pay-test-{uuid.uuid4().hex[:8]}"
    c_res = client.post(
        "/api/v1/admin/courses/create",
        headers=admin_headers,
        json={
            "id": slug,
            "title_fa": "دوره آزمون پرداخت امن",
            "desc_fa": "توضیحات تست",
            "category": "فلسفه",
            "level": "مقدماتی",
            "price": str(price_tomans),
        },
    )
    assert c_res.status_code == 200, c_res.text

    o_res = client.post(
        "/api/v1/orders/create",
        headers=student_headers,
        json={
            "items": [
                {
                    "item_id": slug,
                    "item_type": "course",
                    "title": "دوره آزمون پرداخت امن",
                    "price": 0,
                    "quantity": 1,
                }
            ],
            "recipient_name": "دانش‌پژوه آزمون دوره",
            "recipient_phone": "09123456789",
        },
    )
    assert o_res.status_code == 200, o_res.text
    data = o_res.json()
    assert int(data["total_amount"]) == price_tomans
    return slug, data["order_id"], int(data["total_amount"])


def test_concurrent_payment_init_creates_single_authority(client, student_token):
    """Concurrent /payment/init calls for the same order must yield exactly one active authority."""
    import concurrent.futures

    headers = {"Authorization": f"Bearer {student_token}"}
    order_id, amount = _create_paid_book_order(client, headers)

    def _call_init(_idx):
        return client.post(
            "/api/v1/payment/init",
            headers=headers,
            json={
                "order_id": order_id,
                "gateway": "zarinpal",
                "return_url": "http://localhost:3000/checkout/verify",
            },
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        responses = list(pool.map(_call_init, range(6)))

    ok_tokens = set()
    for r in responses:
        assert r.status_code in (200, 409), f"Unexpected status {r.status_code}: {r.text}"
        if r.status_code == 200:
            body = r.json()
            assert body["amount"] == amount
            ok_tokens.add(body["payment_token"])
        else:
            assert "PAYMENT_CONCURRENT_PROCESSING" in r.text

    assert len(ok_tokens) == 1, f"Expected single idempotent authority, got {ok_tokens}"

    # Verify DB holds exactly one active transaction row for this order
    from sqlalchemy import select
    from backend.app.models.database import async_session
    from backend.app.models.models import PaymentTransaction

    async def _count_active():
        async with async_session() as s:
            rows = (
                await s.execute(
                    select(PaymentTransaction).where(
                        PaymentTransaction.order_id == order_id,
                        PaymentTransaction.status.in_(["pending", "verifying", "paid"]),
                    )
                )
            ).scalars().all()
            return len(rows)

    assert asyncio.run(_count_active()) == 1


def test_duplicate_payment_verify_blocks_replay_and_second_authority(client, student_token):
    """Replaying the same authority OR trying a second authority on a paid order must be rejected."""
    import uuid
    from backend.app.models.database import async_session
    from backend.app.models.models import PaymentTransaction

    headers = {"Authorization": f"Bearer {student_token}"}
    order_id, amount = _create_paid_book_order(client, headers)

    init_res = client.post(
        "/api/v1/payment/init",
        headers=headers,
        json={"order_id": order_id, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/verify"},
    )
    assert init_res.status_code == 200, init_res.text
    authority_1 = init_res.json()["payment_token"]

    # First verify succeeds
    v1 = client.post("/api/v1/payment/verify", headers=headers, json={"authority": authority_1, "status": "OK"})
    assert v1.status_code == 200, v1.text
    assert v1.json()["success"] is True

    # Replay same authority -> 400 PAYMENT_REPLAY_ATTACK
    v_replay = client.post("/api/v1/payment/verify", headers=headers, json={"authority": authority_1, "status": "OK"})
    assert v_replay.status_code == 400

    # Inject a failed historical row vs a distinct pending authority attempt (simulating stale callback)
    from sqlalchemy.exc import IntegrityError

    second_auth = f"SBX-AUTH-SECOND-{uuid.uuid4().hex[:8]}"

    async def _try_second_active_and_verify():
        async with async_session() as s:
            # First prove DB partial unique index blocks a second active row directly
            dup = PaymentTransaction(
                authority=second_auth,
                order_id=order_id,
                user_id="usr-140301",
                gateway="zarinpal",
                amount=amount,
                return_url="http://localhost:3000/checkout/verify",
                status="pending",
            )
            s.add(dup)
            with pytest.raises(IntegrityError):
                await s.commit()
            await s.rollback()

    asyncio.run(_try_second_active_and_verify())

    # Subsequent /init on paid order must also fail with 400
    init2 = client.post(
        "/api/v1/payment/init",
        headers=headers,
        json={"order_id": order_id, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/verify"},
    )
    assert init2.status_code == 400


def test_payment_rejects_wrong_amount_mismatch(client, student_token):
    """If DB transaction amount does not match Order.total_amount (or gateway amount differs), verify must fail."""
    from sqlalchemy import update
    from backend.app.models.database import async_session
    from backend.app.models.models import PaymentTransaction

    headers = {"Authorization": f"Bearer {student_token}"}
    order_id, amount = _create_paid_book_order(client, headers)

    init_res = client.post(
        "/api/v1/payment/init",
        headers=headers,
        json={"order_id": order_id, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/verify"},
    )
    assert init_res.status_code == 200, init_res.text
    authority = init_res.json()["payment_token"]

    # Case A: tamper PaymentTransaction.amount to be lower than Order.total_amount
    async def _tamper_tx_amount(new_amount):
        async with async_session() as s:
            await s.execute(
                update(PaymentTransaction)
                .where(PaymentTransaction.authority == authority)
                .values(amount=new_amount)
            )
            await s.commit()

    asyncio.run(_tamper_tx_amount(max(1000, amount - 50000)))
    bad_ver = client.post("/api/v1/payment/verify", headers=headers, json={"authority": authority, "status": "OK"})
    assert bad_ver.status_code == 400
    assert "مبلغ" in bad_ver.text

    # Case B: restore tx amount, simulate gateway returning wrong amount
    asyncio.run(_tamper_tx_amount(amount))

    async def _fake_wrong_gateway_amount(authority, amount_tomans):
        return {
            "success": True,
            "reference_id": "REF-WRONG-AMT",
            "amount": amount_tomans - 1000,
            "card_mask": "502229******5995",
        }

    with patch("backend.app.services.payment_gateway_service.payment_gateway.verify_payment", side_effect=_fake_wrong_gateway_amount):
        gw_bad = client.post("/api/v1/payment/verify", headers=headers, json={"authority": authority, "status": "OK"})
    assert gw_bad.status_code == 400
    assert "مبلغ" in gw_bad.text

    # Order must still NOT be paid
    ord_check = client.get(f"/api/v1/orders/{order_id}", headers=headers)
    assert ord_check.status_code == 200
    assert ord_check.json()["status"] != "paid"


def test_cancelled_payment_marks_failed_without_enrollment_and_allows_retry(client, admin_token, student_token):
    """Cancelled callback (NOK) marks tx failed with empty card_mask, skips enrollment, and allows retry."""
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    student_headers = {"Authorization": f"Bearer {student_token}"}

    course_id, order_id, amount = _create_paid_course_and_order(client, admin_headers, student_headers, price_tomans=190000)

    init1 = client.post(
        "/api/v1/payment/init",
        headers=student_headers,
        json={"order_id": order_id, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/verify"},
    )
    assert init1.status_code == 200, init1.text
    auth1 = init1.json()["payment_token"]

    cancel_res = client.post(
        "/api/v1/payment/verify",
        headers=student_headers,
        json={"authority": auth1, "status": "NOK"},
    )
    assert cancel_res.status_code == 200, cancel_res.text
    cancel_body = cancel_res.json()
    assert cancel_body["success"] is False
    assert cancel_body["card_mask"] == ""

    # Order must remain unpaid and course NOT enrolled
    ord_res = client.get(f"/api/v1/orders/{order_id}", headers=student_headers)
    assert ord_res.status_code == 200
    assert ord_res.json()["status"] != "paid"

    enr_res = client.get("/api/v1/courses/enrolled", headers=student_headers)
    assert enr_res.status_code == 200
    assert not any(c.get("id") == course_id for c in enr_res.json())

    # Retry /init must succeed with a brand-new authority because partial unique index excludes 'failed'
    init2 = client.post(
        "/api/v1/payment/init",
        headers=student_headers,
        json={"order_id": order_id, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/verify"},
    )
    assert init2.status_code == 200, init2.text
    auth2 = init2.json()["payment_token"]
    assert auth2 != auth1
    assert init2.json()["amount"] == amount

    # Verifying retry authority succeeds and enrolls the student
    ok_res = client.post(
        "/api/v1/payment/verify",
        headers=student_headers,
        json={"authority": auth2, "status": "OK"},
    )
    assert ok_res.status_code == 200, ok_res.text
    assert ok_res.json()["success"] is True

    enr_after = client.get("/api/v1/courses/enrolled", headers=student_headers)
    assert any(c.get("id") == course_id for c in enr_after.json())


def test_live_postgresql_concurrent_payment_init_and_partial_unique_index():
    """Runs against live PostgreSQL 16 when LIVE_POSTGRES_URL is set to verify uq_payment_active_order."""
    import os
    import uuid
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
    from sqlalchemy.orm import sessionmaker
    from backend.app.models.database import build_async_engine_kwargs
    from backend.app.models.models import PaymentTransaction

    live_url = os.getenv("LIVE_POSTGRES_URL", "").strip()
    if not live_url:
        pytest.skip("LIVE_POSTGRES_URL not set; skipped in SQLite-only runs.")

    async def _run():
        eng = create_async_engine(live_url, **build_async_engine_kwargs(live_url))
        Session = sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)
        oid = f"ORD-PG-{uuid.uuid4().hex[:8]}"
        try:
            async with Session() as s1, Session() as s2:
                s1.add(
                    PaymentTransaction(
                        authority=f"PG-AUTH-1-{uuid.uuid4().hex[:6]}",
                        order_id=oid,
                        gateway="zarinpal",
                        amount=150000,
                        return_url="https://zanjirzan.ir/checkout/verify",
                        status="pending",
                    )
                )
                await s1.commit()

                # Second active transaction for same order must be rejected by PostgreSQL partial unique index
                s2.add(
                    PaymentTransaction(
                        authority=f"PG-AUTH-2-{uuid.uuid4().hex[:6]}",
                        order_id=oid,
                        gateway="zarinpal",
                        amount=150000,
                        return_url="https://zanjirzan.ir/checkout/verify",
                        status="pending",
                    )
                )
                with pytest.raises(IntegrityError):
                    await s2.commit()
                await s2.rollback()

                # A failed transaction on the same order MUST be allowed alongside the active one
                s2.add(
                    PaymentTransaction(
                        authority=f"PG-AUTH-FAIL-{uuid.uuid4().hex[:6]}",
                        order_id=oid,
                        gateway="zarinpal",
                        amount=150000,
                        return_url="https://zanjirzan.ir/checkout/verify",
                        status="failed",
                    )
                )
                await s2.commit()

            # Clean up test rows
            from sqlalchemy import delete
            async with Session() as sc:
                await sc.execute(delete(PaymentTransaction).where(PaymentTransaction.order_id == oid))
                await sc.commit()
        finally:
            await eng.dispose()

    asyncio.run(_run())


def test_verify_nok_during_verifying_returns_400_concurrent_processing(client, student_token):
    """Status=NOK while a transaction is in 'verifying' must return 400 PAYMENT_CONCURRENT_PROCESSING."""
    from sqlalchemy import update
    from backend.app.models.database import async_session
    from backend.app.models.models import PaymentTransaction

    headers = {"Authorization": f"Bearer {student_token}"}
    order_id, _ = _create_paid_book_order(client, headers)

    init_res = client.post(
        "/api/v1/payment/init",
        headers=headers,
        json={"order_id": order_id, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/verify"},
    )
    assert init_res.status_code == 200, init_res.text
    authority = init_res.json()["payment_token"]

    async def _set_verifying():
        async with async_session() as s:
            await s.execute(
                update(PaymentTransaction)
                .where(PaymentTransaction.authority == authority)
                .values(status="verifying")
            )
            await s.commit()

    asyncio.run(_set_verifying())

    nok_res = client.post("/api/v1/payment/verify", headers=headers, json={"authority": authority, "status": "NOK"})
    assert nok_res.status_code == 400, nok_res.text
    assert "PAYMENT_CONCURRENT_PROCESSING" in nok_res.text or "همزمان" in nok_res.text


def test_non_admin_cannot_verify_orphan_payment_transaction_without_user_id(client, student_token):
    """Non-admin users must receive 403 when attempting to verify a transaction with user_id=None."""
    import uuid
    from backend.app.models.database import async_session
    from backend.app.models.models import PaymentTransaction

    orphan_auth = f"SBX-ORPHAN-{uuid.uuid4().hex[:10]}"
    orphan_oid = f"ORD-ORPHAN-{uuid.uuid4().hex[:8]}"

    async def _insert_orphan():
        async with async_session() as s:
            s.add(
                PaymentTransaction(
                    authority=orphan_auth,
                    order_id=orphan_oid,
                    user_id=None,
                    gateway="zarinpal",
                    amount=150000,
                    return_url="http://localhost:3000/checkout/verify",
                    status="pending",
                )
            )
            await s.commit()

    asyncio.run(_insert_orphan())

    headers = {"Authorization": f"Bearer {student_token}"}
    res = client.post("/api/v1/payment/verify", headers=headers, json={"authority": orphan_auth, "status": "OK"})
    assert res.status_code == 403, res.text


def test_init_releases_db_tx_and_pool_before_zarinpal_http(client, student_token):
    """R0 & R0c: /payment/init must release DB transaction and pool connection before calling Zarinpal."""
    import backend.app.api.v1.endpoints.payment as pay_mod

    headers = {"Authorization": f"Bearer {student_token}"}
    order_id, amount = _create_paid_book_order(client, headers)

    captured_db = {}
    in_tx_during_http = []
    orig_load = pay_mod._load_order_for_update
    orig_req = pay_mod.payment_gateway.request_payment

    async def spy_load(db, oid):
        captured_db["db"] = db
        return await orig_load(db, oid)

    async def spy_req(amount_tomans, callback_url, description, mobile=None):
        in_tx_during_http.append(captured_db["db"].in_transaction())
        return await orig_req(amount_tomans, callback_url, description, mobile=mobile)

    with (
        patch.object(pay_mod, "_load_order_for_update", side_effect=spy_load),
        patch.object(pay_mod.payment_gateway, "request_payment", side_effect=spy_req),
    ):
        res = client.post(
            "/api/v1/payment/init",
            headers=headers,
            json={"order_id": order_id, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
        )
    assert res.status_code == 200, res.text
    assert res.json()["amount"] == amount
    assert in_tx_during_http == [False], f"DB tx remained open during gateway HTTP: {in_tx_during_http}"


def test_late_request_json_response_does_not_resurrect_expired_initiating_row(client, student_token):
    """Refinement 1: If 'initiating' expired and transitioned to 'failed', a late request.json must NOT promote it to 'pending'."""
    from datetime import datetime, timedelta
    from sqlalchemy import select, update
    import backend.app.api.v1.endpoints.payment as pay_mod
    from backend.app.models.database import async_session
    from backend.app.models.models import PaymentTransaction

    headers = {"Authorization": f"Bearer {student_token}"}
    order_id, _ = _create_paid_book_order(client, headers)

    async def late_gateway_req(amount_tomans, callback_url, description, mobile=None):
        # Simulate another worker expiring this 'initiating' row while request.json was in flight
        async with async_session() as s:
            await s.execute(
                update(PaymentTransaction)
                .where(
                    PaymentTransaction.order_id == order_id,
                    PaymentTransaction.status == "initiating",
                )
                .values(
                    status="failed",
                    gateway_status="INIT_LEASE_EXPIRED",
                    lease_token=None,
                    lease_expires_at=None,
                    updated_at=datetime.utcnow() - timedelta(seconds=1),
                )
            )
            await s.commit()
        return {
            "success": True,
            "payment_token": "A0000LATEAUTHORITY123456",
            "gateway_redirect_url": "https://payment.zarinpal.com/pg/StartPay/A0000LATEAUTHORITY123456",
            "amount": amount_tomans,
        }

    with patch.object(pay_mod.payment_gateway, "request_payment", side_effect=late_gateway_req):
        res = client.post(
            "/api/v1/payment/init",
            headers=headers,
            json={"order_id": order_id, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
        )
    assert res.status_code == 409, f"Expected 409 PAYMENT_LEASE_LOST, got {res.status_code}: {res.text}"
    assert "PAYMENT_LEASE_LOST" in res.text

    async def _check_rows():
        async with async_session() as s:
            rows = (
                await s.execute(select(PaymentTransaction).where(PaymentTransaction.order_id == order_id))
            ).scalars().all()
            return [(r.authority, r.status) for r in rows]

    rows = asyncio.run(_check_rows())
    assert len(rows) == 1
    assert rows[0][1] == "failed"
    assert rows[0][0] != "A0000LATEAUTHORITY123456"


def test_settlement_db_error_and_empty_ref_id_move_to_needs_reconciliation(client, student_token):
    """R2 & R4b: Empty ref_id or DB error during settlement must transition to needs_reconciliation (202), never stuck verifying."""
    from sqlalchemy import select
    from sqlalchemy.exc import TimeoutError as SATimeout
    import backend.app.api.v1.endpoints.payment as pay_mod
    from backend.app.models.database import async_session
    from backend.app.models.models import PaymentTransaction

    headers = {"Authorization": f"Bearer {student_token}"}

    # Case A: empty ref_id from verify_payment
    oid1, _ = _create_paid_book_order(client, headers)
    a1 = client.post(
        "/api/v1/payment/init",
        headers=headers,
        json={"order_id": oid1, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
    ).json()["payment_token"]

    async def vp_empty_ref(authority, amount_tomans):
        return {"success": True, "reference_id": "", "amount": amount_tomans, "card_mask": ""}

    with patch.object(pay_mod.payment_gateway, "verify_payment", side_effect=vp_empty_ref):
        r1 = client.post("/api/v1/payment/verify", headers=headers, json={"authority": a1, "status": "OK"})
    assert r1.status_code == 202, r1.text
    assert r1.json()["status"] == "needs_reconciliation"

    # Case B: settlement re-lock raises SATimeout after gateway verify succeeded
    oid2, _ = _create_paid_book_order(client, headers)
    a2 = client.post(
        "/api/v1/payment/init",
        headers=headers,
        json={"order_id": oid2, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
    ).json()["payment_token"]

    orig_lock = pay_mod._load_order_for_update
    lock_calls = {"n": 0}

    async def flaky_lock(db, oid):
        lock_calls["n"] += 1
        if lock_calls["n"] == 2:
            raise SATimeout("pool timeout")
        return await orig_lock(db, oid)

    with patch.object(pay_mod, "_load_order_for_update", side_effect=flaky_lock):
        r2 = client.post("/api/v1/payment/verify", headers=headers, json={"authority": a2, "status": "OK"})
    assert r2.status_code == 202, r2.text
    assert r2.json()["status"] == "needs_reconciliation"

    async def _statuses():
        async with async_session() as s:
            rows = (
                await s.execute(select(PaymentTransaction).where(PaymentTransaction.authority.in_([a1, a2])))
            ).scalars().all()
            return {r.authority: (r.status, r.reference_id, r.gateway_status) for r in rows}

    st = asyncio.run(_statuses())
    assert st[a1][0] == "needs_reconciliation"
    assert st[a1][2] == "MISSING_REF_ID"
    assert st[a2][0] == "needs_reconciliation"
    assert st[a2][1]  # reference_id was preserved!
    assert st[a2][2] == "VERIFIED_SETTLEMENT_ERROR"
