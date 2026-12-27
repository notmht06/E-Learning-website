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
                callback_url="https://zanjirzanhosseini.ir/checkout/verify",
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
            assert gw.build_start_pay_url("S00000000000000000000000000000001234", "https://zanjirzanhosseini.ir/cb").startswith(
                "https://sandbox.zarinpal.com/pg/StartPay/S"
            )

            with pytest.raises(AppException) as low_exc:
                await gw.request_payment(500, "https://zanjirzanhosseini.ir/cb", "کمتر از حداقل")
            assert low_exc.value.code == "PAYMENT_AMOUNT_TOO_LOW"
            assert low_exc.value.status_code == 400

            with pytest.raises(AppException) as req_exc:
                await gw.request_payment(10000, "https://zanjirzanhosseini.ir/cb", "خطای ساختار")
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
                        return_url="https://zanjirzanhosseini.ir/checkout/verify",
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
                        return_url="https://zanjirzanhosseini.ir/checkout/verify",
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
                        return_url="https://zanjirzanhosseini.ir/checkout/verify",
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

    async def spy_req(amount_tomans, callback_url, description, mobile=None, order_id=None):
        in_tx_during_http.append(captured_db["db"].in_transaction())
        return await orig_req(amount_tomans, callback_url, description, mobile=mobile, order_id=order_id)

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

    async def late_gateway_req(amount_tomans, callback_url, description, mobile=None, order_id=None):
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


def test_inconclusive_errors_429_408_minus50_minus53_and_nok_never_mark_failed(client, student_token):
    """R1, R3 & Refinement 2: 429, 408, -50, -52, -53, and NOK+IN_BANK/UNKNOWN go to needs_reconciliation, NOT failed."""
    from sqlalchemy import select
    import backend.app.api.v1.endpoints.payment as pay_mod
    from backend.app.models.database import async_session
    from backend.app.models.models import PaymentTransaction
    from backend.app.services.payment_gateway_service import PaymentGatewayClientError

    headers = {"Authorization": f"Bearer {student_token}"}

    async def _get_status(auth):
        async with async_session() as s:
            r = (await s.execute(select(PaymentTransaction).where(PaymentTransaction.authority == auth))).scalar_one()
            return r.status, r.gateway_status

    def _new_pending():
        oid, _ = _create_paid_book_order(client, headers)
        resp = client.post(
            "/api/v1/payment/init",
            headers=headers,
            json={"order_id": oid, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
        )
        assert resp.status_code == 200, resp.text
        return oid, resp.json()["payment_token"]

    # 1. Bare PaymentGatewayClientError ("HTTP 429"), HTTP 408, -50, -52, -53
    cases = [
        ("429_bare", PaymentGatewayClientError("HTTP 429", status_code=502)),
        ("408_http", PaymentGatewayClientError("Timeout", status_code=502, http_status=408)),
        ("minus_50", PaymentGatewayClientError("Amount mismatch", status_code=502, http_status=422, error_code=-50)),
        ("minus_53", PaymentGatewayClientError("Merchant mismatch", status_code=502, http_status=422, error_code=-53)),
        ("minus_52", PaymentGatewayClientError("Unexpected error", status_code=502, http_status=422, error_code=-52)),
    ]
    for label, err in cases:
        oid, auth = _new_pending()

        async def _raise_err(endpoint, payload, _e=err):
            raise _e

        with (
            patch.object(pay_mod.payment_gateway, "_should_call_zarinpal", return_value=True),
            patch.object(pay_mod.payment_gateway, "_post_zarinpal_async", side_effect=_raise_err),
        ):
            r = client.post("/api/v1/payment/verify", headers=headers, json={"authority": auth, "status": "OK"})
        assert r.status_code == 202, f"{label}: expected 202, got {r.status_code} {r.text}"
        assert r.json()["status"] == "needs_reconciliation"
        st, _ = asyncio.run(_get_status(auth))
        assert st == "needs_reconciliation", f"{label}: expected needs_reconciliation, got {st}"
        # Re-init must be blocked with 409 so user is never double-charged!
        reinit = client.post(
            "/api/v1/payment/init",
            headers=headers,
            json={"order_id": oid, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
        )
        assert reinit.status_code == 409, f"{label}: expected 409 on reinit, got {reinit.status_code}"

    # 2. Client Status=NOK when gateway inquiry says IN_BANK -> needs_reconciliation (NOT failed)
    _, auth_nok_bank = _new_pending()

    async def _post_in_bank(endpoint, payload):
        assert endpoint == "inquiry.json"
        return {"data": {"status": "IN_BANK", "code": 100, "message": "In bank"}, "errors": []}

    with (
        patch.object(pay_mod.payment_gateway, "_should_call_zarinpal", return_value=True),
        patch.object(pay_mod.payment_gateway, "_post_zarinpal_async", side_effect=_post_in_bank),
    ):
        rn = client.post("/api/v1/payment/verify", headers=headers, json={"authority": auth_nok_bank, "status": "NOK"})
    assert rn.status_code == 202, rn.text
    st_nok, gw_nok = asyncio.run(_get_status(auth_nok_bank))
    assert st_nok == "needs_reconciliation"
    assert gw_nok == "IN_BANK"

    # 3. Client Status=NOK when gateway inquiry says PAID -> automatically verifies and settles as paid!
    oid_nok_paid, auth_nok_paid = _new_pending()

    async def _post_paid_then_verify(endpoint, payload):
        if endpoint == "inquiry.json":
            return {"data": {"status": "PAID", "code": 100}, "errors": []}
        assert endpoint == "verify.json"
        return {"data": {"code": 100, "ref_id": 778899, "card_pan": "502229******5995"}, "errors": []}

    with (
        patch.object(pay_mod.payment_gateway, "_should_call_zarinpal", return_value=True),
        patch.object(pay_mod.payment_gateway, "_post_zarinpal_async", side_effect=_post_paid_then_verify),
    ):
        rp = client.post("/api/v1/payment/verify", headers=headers, json={"authority": auth_nok_paid, "status": "NOK"})
    assert rp.status_code == 200, rp.text
    assert rp.json()["success"] is True
    assert rp.json()["reference_id"] == "778899"
    assert asyncio.run(_get_status(auth_nok_paid))[0] == "paid"

    # 4. Definitive verify error -51 / -54 -> marks failed cleanly
    _, auth_fail51 = _new_pending()

    async def _raise_51(endpoint, payload):
        raise PaymentGatewayClientError("Session not active", status_code=502, http_status=422, error_code=-51)

    with (
        patch.object(pay_mod.payment_gateway, "_should_call_zarinpal", return_value=True),
        patch.object(pay_mod.payment_gateway, "_post_zarinpal_async", side_effect=_raise_51),
    ):
        rf = client.post("/api/v1/payment/verify", headers=headers, json={"authority": auth_fail51, "status": "OK"})
    assert rf.status_code == 200, rf.text
    assert rf.json()["success"] is False
    assert rf.json()["status"] == "failed"
    assert asyncio.run(_get_status(auth_fail51))[0] == "failed"


def test_expired_pending_authority_is_inquired_before_reissue(client, student_token):
    """R0b: Stale pending authority is never blindly reused; gateway inquiry runs first."""
    from datetime import datetime, timedelta
    from sqlalchemy import update
    import backend.app.api.v1.endpoints.payment as pay_mod
    from backend.app.models.database import async_session
    from backend.app.models.models import PaymentTransaction

    headers = {"Authorization": f"Bearer {student_token}"}
    oid, _ = _create_paid_book_order(client, headers)
    a_old = client.post(
        "/api/v1/payment/init",
        headers=headers,
        json={"order_id": oid, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
    ).json()["payment_token"]

    # Age the authority 48h into the past
    async def _expire():
        async with async_session() as s:
            await s.execute(
                update(PaymentTransaction)
                .where(PaymentTransaction.authority == a_old)
                .values(expires_at=datetime.utcnow() - timedelta(hours=48))
            )
            await s.commit()

    asyncio.run(_expire())

    inquired = []

    async def _inq_failed(auth):
        inquired.append(auth)
        return {"status": "FAILED", "code": -51, "final": True, "retryable": False, "message": "expired"}

    with patch.object(pay_mod.payment_gateway, "inquire_payment", side_effect=_inq_failed):
        r_new = client.post(
            "/api/v1/payment/init",
            headers=headers,
            json={"order_id": oid, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
        )
    assert r_new.status_code == 200, r_new.text
    assert inquired == [a_old]
    assert r_new.json()["payment_token"] != a_old


def test_production_return_url_requires_https_and_rejects_localhost():
    """R4c: Production return_url must use https and reject localhost/http downgrades."""
    import backend.app.api.v1.endpoints.payment as pay_mod

    with patch.object(settings, "ENVIRONMENT", "production"):
        with patch.object(settings, "ALLOWED_ORIGINS", ["https://zanjirzanhosseini.ir", "http://localhost:3000"]):
            assert pay_mod._validate_return_url("https://zanjirzanhosseini.ir/checkout/callback") == "https://zanjirzanhosseini.ir/checkout/callback"
            for bad in (
                "http://zanjirzanhosseini.ir/checkout/callback",
                "http://localhost:3000/checkout/callback",
                "https://localhost:3000/checkout/callback",
                "https://evil.example/checkout/callback",
            ):
                with pytest.raises(AppException):
                    pay_mod._validate_return_url(bad)


def test_reconciler_recovers_stuck_verifying_with_backoff_concurrency_safety_and_admin_alert(client, admin_token, student_token):
    """Refinement 4: Concurrent reconciler runs are lease-safe, apply backoff, recover R2, and alert admins."""
    from datetime import datetime, timedelta
    from sqlalchemy import select, update
    import backend.app.services.payment_reconciliation as rec_mod
    from backend.app.models.database import async_session
    from backend.app.models.models import OutboxEvent, PaymentTransaction, StudentNotification

    student_headers = {"Authorization": f"Bearer {student_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Recover expired 'verifying' row that already captured ref_id (R2 scenario)
    oid1, _ = _create_paid_book_order(client, student_headers)
    a1 = client.post(
        "/api/v1/payment/init",
        headers=student_headers,
        json={"order_id": oid1, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
    ).json()["payment_token"]

    async def _seed_stuck_r2():
        async with async_session() as s:
            await s.execute(
                update(PaymentTransaction)
                .where(PaymentTransaction.authority == a1)
                .values(
                    status="verifying",
                    reference_id="REF-RECOVERED-R2",
                    card_mask="502229******5995",
                    lease_token="dead-worker-lease",
                    lease_expires_at=datetime.utcnow() - timedelta(seconds=120),
                    gateway_status="VERIFIED_SETTLEMENT_ERROR",
                )
            )
            await s.commit()

    asyncio.run(_seed_stuck_r2())

    # Run two reconcilers concurrently; only one wins the lease and settles atomically!
    async def _concurrent_reconcile():
        return await asyncio.gather(
            rec_mod.reconcile_single_payment(a1, force=False),
            rec_mod.reconcile_single_payment(a1, force=False),
        )

    res_pair = asyncio.run(_concurrent_reconcile())
    outcomes = sorted(r["outcome"] for r in res_pair)
    assert outcomes == ["paid", "skipped_locked"], f"Unexpected concurrent reconcile outcomes: {res_pair}"

    # 2. Expired 'initiating' row is swept to 'failed'
    oid2, _ = _create_paid_book_order(client, student_headers)

    async def _seed_expired_init():
        async with async_session() as s:
            s.add(
                PaymentTransaction(
                    authority="INIT-EXPIRED-SWEEP-01",
                    order_id=oid2,
                    user_id="usr-140301",
                    gateway="zarinpal",
                    amount=150000,
                    return_url="http://localhost:3000/checkout/callback",
                    status="initiating",
                    lease_token="stale-init-tok",
                    lease_expires_at=datetime.utcnow() - timedelta(seconds=60),
                    created_at=datetime.utcnow() - timedelta(minutes=2),
                    updated_at=datetime.utcnow() - timedelta(minutes=2),
                )
            )
            await s.commit()

    asyncio.run(_seed_expired_init())
    sweep = asyncio.run(rec_mod.reconcile_stale_payments(batch_size=20))
    assert sweep["initiating_expired"] >= 1

    # 3. Backoff + admin alert after threshold (3 inconclusive IN_BANK attempts)
    oid3, _ = _create_paid_book_order(client, student_headers)
    a3 = client.post(
        "/api/v1/payment/init",
        headers=student_headers,
        json={"order_id": oid3, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
    ).json()["payment_token"]

    async def _seed_due_reconcile():
        async with async_session() as s:
            await s.execute(
                update(PaymentTransaction)
                .where(PaymentTransaction.authority == a3)
                .values(
                    status="needs_reconciliation",
                    reconcile_attempts=2,
                    next_reconcile_at=datetime.utcnow() - timedelta(seconds=5),
                )
            )
            await s.commit()

    asyncio.run(_seed_due_reconcile())

    async def _inq_in_bank(_auth):
        return {"status": "IN_BANK", "code": 100, "final": False, "retryable": True, "message": "in bank"}

    with patch.object(rec_mod.payment_gateway, "inquire_payment", side_effect=_inq_in_bank):
        r_alert = asyncio.run(rec_mod.reconcile_single_payment(a3, force=False))
        # Immediate non-forced retry must respect exponential backoff!
        r_backoff = asyncio.run(rec_mod.reconcile_single_payment(a3, force=False))

    assert r_alert["outcome"] == "reconciling"
    assert r_alert["attempts"] == 3
    assert r_alert["backoff_seconds"] == 120
    assert r_alert["alert_created"] is True
    assert r_backoff["outcome"] == "skipped_backoff"

    async def _check_alert():
        async with async_session() as s:
            ev = (
                await s.execute(
                    select(OutboxEvent).where(OutboxEvent.idempotency_key == f"payment.alert_admin:{a3}:stuck")
                )
            ).scalar_one_or_none()
            notifs = (
                await s.execute(
                    select(StudentNotification).where(StudentNotification.title == "هشدار تراکنش بانکی نیازمند بررسی")
                )
            ).scalars().all()
            return ev is not None, len(notifs)

    has_ev, notif_count = asyncio.run(_check_alert())
    assert has_ev is True
    assert notif_count >= 1

    # Admin list API returns a3
    list_res = client.get("/api/v1/admin/payments/reconciliation", headers=admin_headers)
    assert list_res.status_code == 200, list_res.text
    assert any(tx["authority"] == a3 for tx in list_res.json()["transactions"])


def test_admin_manual_mark_failed_re_inquires_and_blocks_paid_or_in_bank(client, admin_token, student_token):
    """Refinement 3: Admin manual mark_failed must re-query gateway and refuse PAID/VERIFIED/IN_BANK/UNKNOWN."""
    from datetime import datetime, timedelta
    from sqlalchemy import select, update
    import backend.app.services.payment_reconciliation as rec_mod
    from backend.app.models.database import async_session
    from backend.app.models.models import PaymentTransaction

    student_headers = {"Authorization": f"Bearer {student_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    oid, _ = _create_paid_book_order(client, student_headers)
    auth = client.post(
        "/api/v1/payment/init",
        headers=student_headers,
        json={"order_id": oid, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
    ).json()["payment_token"]

    async def _park():
        async with async_session() as s:
            await s.execute(
                update(PaymentTransaction)
                .where(PaymentTransaction.authority == auth)
                .values(status="needs_reconciliation", next_reconcile_at=datetime.utcnow() + timedelta(minutes=5))
            )
            await s.commit()

    asyncio.run(_park())

    for gw_status in ("PAID", "VERIFIED", "IN_BANK", "UNKNOWN"):
        async def _mock_inq(_auth, _s=gw_status):
            return {"status": _s, "final": _s in ("PAID", "VERIFIED"), "message": _s}

        with patch.object(rec_mod.payment_gateway, "inquire_payment", side_effect=_mock_inq):
            res = client.post(
                f"/api/v1/admin/payments/{auth}/resolve",
                headers=admin_headers,
                json={"action": "mark_failed", "admin_note": "بررسی دستی"},
            )
        assert res.status_code == 409, f"{gw_status}: expected 409, got {res.status_code} {res.text}"

    # When gateway confirms FAILED, admin manual mark_failed succeeds
    async def _mock_inq_fail(_auth):
        return {"status": "FAILED", "final": True, "message": "failed"}

    with patch.object(rec_mod.payment_gateway, "inquire_payment", side_effect=_mock_inq_fail):
        ok = client.post(
            f"/api/v1/admin/payments/{auth}/resolve",
            headers=admin_headers,
            json={"action": "mark_failed", "admin_note": "پس از استعلام قطعی ناموفق ثبت شد"},
        )
    assert ok.status_code == 200, ok.text
    assert ok.json()["transaction"]["status"] == "failed"

    async def _read_tx():
        async with async_session() as s:
            return (await s.execute(select(PaymentTransaction).where(PaymentTransaction.authority == auth))).scalar_one()

    tx_row = asyncio.run(_read_tx())
    assert tx_row.status == "failed"
    assert tx_row.admin_note == "پس از استعلام قطعی ناموفق ثبت شد"
    assert tx_row.resolved_by_admin_id is not None


def test_compose_files_schedule_payment_reconciler_automatically():
    """Refinement 4: Both docker-compose.4gb.yml and docker-compose.prod.yml run payment reconciler automatically."""
    from pathlib import Path

    c4 = Path("docker-compose.4gb.yml").read_text(encoding="utf-8")
    assert "ENABLE_PAYMENT_RECONCILER" in c4
    assert "PAYMENT_RECONCILE_INTERVAL_SECONDS" in c4

    cp = Path("docker-compose.prod.yml").read_text(encoding="utf-8")
    assert "payment-reconciler:" in cp
    assert "--payment-reconciler" in cp


def test_duplicate_course_orders_blocked_and_double_paid_course_flagged_for_refund(client, admin_token, student_token):
    """R4 & Refinement 6: Owned course orders blocked (409), two orders for same course cannot both init, and race double-pay flags needs_refund."""
    import uuid
    from sqlalchemy import select
    from backend.app.models.database import async_session
    from backend.app.models.models import Order, PaymentTransaction
    from backend.tests.auth_helpers import register_and_verify_student

    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    student_headers = {"Authorization": f"Bearer {student_token}"}

    # 1. Create a paid course
    slug = f"course-dup-{uuid.uuid4().hex[:8]}"
    cr = client.post(
        "/api/v1/admin/courses/create",
        headers=admin_headers,
        json={
            "id": slug,
            "title_fa": "دوره آزمون خرید تکراری",
            "desc_fa": "تست",
            "category": "فلسفه",
            "level": "مقدماتی",
            "price": "210000",
        },
    )
    assert cr.status_code == 200, cr.text

    # Fresh student so no seeded enrollments interfere
    phone = f"0916{uuid.uuid4().int % 10000000:07d}"
    reg = register_and_verify_student(client, "دانشجوی آزمون تکرار", phone, "DupPass#2026")
    assert reg.status_code == 200, reg.text
    stu_h = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # 2. Create two separate orders for the SAME course BEFORE either is paid
    o1 = client.post(
        "/api/v1/orders/create",
        headers=stu_h,
        json={"items": [{"item_id": slug, "item_type": "course", "title": "دوره تست", "price": 0, "quantity": 1}]},
    )
    o2 = client.post(
        "/api/v1/orders/create",
        headers=stu_h,
        json={"items": [{"item_id": slug, "item_type": "course", "title": "دوره تست", "price": 0, "quantity": 1}]},
    )
    assert o1.status_code == 200 and o2.status_code == 200
    oid1, oid2 = o1.json()["order_id"], o2.json()["order_id"]

    # 3. Initiating payment on order 1 succeeds; initiating on order 2 MUST be rejected (409)!
    i1 = client.post(
        "/api/v1/payment/init",
        headers=stu_h,
        json={"order_id": oid1, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
    )
    assert i1.status_code == 200, i1.text
    a1 = i1.json()["payment_token"]

    i2_blocked = client.post(
        "/api/v1/payment/init",
        headers=stu_h,
        json={"order_id": oid2, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
    )
    assert i2_blocked.status_code == 409, i2_blocked.text
    assert "COURSE_PAYMENT_ALREADY_IN_PROGRESS" in i2_blocked.text

    # 4. Complete payment on order 1 -> enrolling student
    v1 = client.post("/api/v1/payment/verify", headers=stu_h, json={"authority": a1, "status": "OK"})
    assert v1.status_code == 200, v1.text
    assert v1.json()["success"] is True
    assert v1.json()["needs_refund"] is False

    # 5. Creating a 3rd order for the already-owned course MUST be blocked at /orders/create (409)
    o3 = client.post(
        "/api/v1/orders/create",
        headers=stu_h,
        json={"items": [{"item_id": slug, "item_type": "course", "title": "دوره تست", "price": 0, "quantity": 1}]},
    )
    assert o3.status_code == 409, o3.text
    assert "COURSE_ALREADY_OWNED" in o3.text

    # 6. Simulate race where a bank-paid second authority arrives for oid2 after oid1 enrolled the student
    race_auth2 = f"SBX-AUTH-RACE-{uuid.uuid4().hex[:8]}"

    async def _seed_race_tx():
        async with async_session() as s:
            s.add(
                PaymentTransaction(
                    authority=race_auth2,
                    order_id=oid2,
                    user_id=reg.json()["id"],
                    gateway="zarinpal",
                    amount=210000,
                    return_url="http://localhost:3000/checkout/callback",
                    status="pending",
                )
            )
            await s.commit()

    asyncio.run(_seed_race_tx())
    v2 = client.post("/api/v1/payment/verify", headers=stu_h, json={"authority": race_auth2, "status": "OK"})
    assert v2.status_code == 200, v2.text
    assert v2.json()["success"] is True
    assert v2.json()["needs_refund"] is True

    async def _check_refund_flag():
        async with async_session() as s:
            tx2 = (await s.execute(select(PaymentTransaction).where(PaymentTransaction.authority == race_auth2))).scalar_one()
            ord2 = (await s.execute(select(Order).where(Order.id == oid2))).scalar_one()
            return tx2.status, tx2.needs_refund, tx2.refund_reason, ord2.status

    st, nr, rr, ost = asyncio.run(_check_refund_flag())
    assert st == "paid"
    assert nr is True
    assert slug in (rr or "")
    assert ost == "refund_required"

    # Admin can mark refunded cleanly
    res_ref = client.post(
        f"/api/v1/admin/payments/{race_auth2}/resolve",
        headers=admin_headers,
        json={"action": "mark_refunded", "admin_note": "بازپرداخت بانکی انجام شد"},
    )
    assert res_ref.status_code == 200, res_ref.text
    assert res_ref.json()["transaction"]["needs_refund"] is False

    # Seeded student already owning course-ishraq must also be blocked from re-ordering it
    seeded_dup = client.post(
        "/api/v1/orders/create",
        headers=student_headers,
        json={"items": [{"item_id": "course-ishraq", "item_type": "course", "title": "حکمت اشراق", "price": 0, "quantity": 1}]},
    )
    assert seeded_dup.status_code == 409, seeded_dup.text


def test_legacy_pending_without_expires_at_falls_back_to_created_at_and_inquires_first(client, student_token):
    """Legacy pending rows with expires_at=NULL expire using created_at + TTL and MUST call inquiry.json before failing."""
    from datetime import datetime, timedelta
    from sqlalchemy import select, update
    import backend.app.api.v1.endpoints.payment as pay_mod
    from backend.app.models.database import async_session
    from backend.app.models.models import PaymentTransaction
    from backend.app.services.payment_reconciliation import reconcile_stale_payments

    headers = {"Authorization": f"Bearer {student_token}"}

    # Case 1: /payment/init sees legacy pending row (expires_at=NULL, created_at=48h ago), calls inquiry.json -> FAILED -> rotates
    order1, _ = _create_paid_book_order(client, headers)
    init1 = client.post(
        "/api/v1/payment/init",
        headers=headers,
        json={"order_id": order1, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
    )
    assert init1.status_code == 200, init1.text
    old_auth1 = init1.json()["payment_token"]

    async def _make_legacy(auth: str, age_hours: int):
        async with async_session() as s:
            await s.execute(
                update(PaymentTransaction)
                .where(PaymentTransaction.authority == auth)
                .values(expires_at=None, created_at=datetime.utcnow() - timedelta(hours=age_hours))
            )
            await s.commit()

    asyncio.run(_make_legacy(old_auth1, 48))

    inquired = []

    async def _inq_failed(auth: str):
        inquired.append(auth)
        return {"status": "FAILED", "code": -54, "final": True, "retryable": False, "message": "expired"}

    with patch.object(pay_mod.payment_gateway, "inquire_payment", side_effect=_inq_failed):
        init1_retry = client.post(
            "/api/v1/payment/init",
            headers=headers,
            json={"order_id": order1, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
        )
    assert init1_retry.status_code == 200, init1_retry.text
    assert old_auth1 in inquired, "Must inquire gateway before marking legacy pending row failed"
    assert init1_retry.json()["payment_token"] != old_auth1

    async def _get_status(auth: str):
        async with async_session() as s:
            return (await s.execute(select(PaymentTransaction.status).where(PaymentTransaction.authority == auth))).scalar_one()

    assert asyncio.run(_get_status(old_auth1)) == "failed"

    # Case 2: reconciler picks up legacy pending row with expires_at=NULL and stale created_at, inquires before failing
    order2, _ = _create_paid_book_order(client, headers)
    init2 = client.post(
        "/api/v1/payment/init",
        headers=headers,
        json={"order_id": order2, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
    )
    assert init2.status_code == 200, init2.text
    old_auth2 = init2.json()["payment_token"]
    asyncio.run(_make_legacy(old_auth2, 48))

    inquired2 = []

    async def _inq_unknown(auth: str):
        inquired2.append(auth)
        return {"status": "UNKNOWN", "code": None, "final": False, "retryable": True, "message": "timeout"}

    with patch.object(pay_mod.payment_gateway, "inquire_payment", side_effect=_inq_unknown):
        summary = asyncio.run(reconcile_stale_payments(batch_size=50))
    assert old_auth2 in inquired2, f"Reconciler did not pick up legacy pending row: {summary}"
    assert asyncio.run(_get_status(old_auth2)) == "needs_reconciliation"

    # Case 3: fresh legacy pending row (expires_at=NULL, created_at=10s ago) must NOT rotate yet
    order3, _ = _create_paid_book_order(client, headers)
    init3 = client.post(
        "/api/v1/payment/init",
        headers=headers,
        json={"order_id": order3, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
    )
    assert init3.status_code == 200, init3.text
    fresh_auth = init3.json()["payment_token"]
    asyncio.run(_make_legacy(fresh_auth, 0))
    init3_again = client.post(
        "/api/v1/payment/init",
        headers=headers,
        json={"order_id": order3, "gateway": "zarinpal", "return_url": "http://localhost:3000/checkout/callback"},
    )
    assert init3_again.status_code == 200, init3_again.text
    assert init3_again.json()["payment_token"] == fresh_auth
