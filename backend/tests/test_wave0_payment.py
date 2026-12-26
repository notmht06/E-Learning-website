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
