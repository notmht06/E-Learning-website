"""
Iranian Payment Gateway Integration Service (Zarinpal v4 / Official Sandbox / Local Test Fallback).
Official documentation:
- https://www.zarinpal.com/docs/paymentGateway/connectToGateway.html
- https://www.zarinpal.com/docs/paymentGateway/sandbox.html
- https://www.zarinpal.com/docs/paymentGateway/errorList.html
"""
import logging
import uuid
from typing import Dict, Any, Optional

import httpx

from backend.app.core.config import settings
from backend.app.core.exceptions import AppException

logger = logging.getLogger("platform.payment")

ZARINPAL_PROD_BASE = "https://payment.zarinpal.com/pg/v4/payment"
ZARINPAL_PROD_STARTPAY = "https://payment.zarinpal.com/pg/StartPay"
ZARINPAL_SANDBOX_BASE = "https://sandbox.zarinpal.com/pg/v4/payment"
ZARINPAL_SANDBOX_STARTPAY = "https://sandbox.zarinpal.com/pg/StartPay"
MIN_AMOUNT_TOMANS = 1000  # 10,000 Rials minimum per Zarinpal v4 specification
PLACEHOLDER_MERCHANT = "zarinpal-sandbox-merchant-1403"


def _extract_data_dict(res: Any) -> Dict[str, Any]:
    """Zarinpal v4 returns 'data': [] on errors; normalize safely to a dict."""
    if not isinstance(res, dict):
        return {}
    raw_data = res.get("data")
    return raw_data if isinstance(raw_data, dict) else {}


def _extract_error_message(res: Any) -> str:
    if not isinstance(res, dict):
        return ""
    errors = res.get("errors")
    if isinstance(errors, dict):
        msg = errors.get("message")
        code = errors.get("code")
        if msg and code is not None:
            return f"{msg} (کد: {code})"
        return str(msg or code or "")
    if isinstance(errors, list) and errors:
        return str(errors[0])
    return ""


class PaymentGatewayClientError(AppException):
    """Non-retryable 4xx/validation rejection from payment gateway."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(
            message=message,
            code="PAYMENT_GATEWAY_REJECTED",
            status_code=status_code,
        )


class PaymentGatewayService:
    @property
    def merchant_id(self) -> str:
        return getattr(settings, "ZARINPAL_MERCHANT_ID", PLACEHOLDER_MERCHANT)

    @property
    def is_sandbox(self) -> bool:
        return (
            getattr(settings, "PAYMENT_MODE", "sandbox") == "sandbox"
            and getattr(settings, "ENVIRONMENT", "development") != "production"
        )

    @property
    def use_online_sandbox(self) -> bool:
        return self.is_sandbox and bool(getattr(settings, "ZARINPAL_SANDBOX_ONLINE", False))

    @property
    def api_base_url(self) -> str:
        return ZARINPAL_SANDBOX_BASE if self.use_online_sandbox else ZARINPAL_PROD_BASE

    @property
    def start_pay_base_url(self) -> str:
        return ZARINPAL_SANDBOX_STARTPAY if self.use_online_sandbox else ZARINPAL_PROD_STARTPAY

    def _has_real_merchant(self) -> bool:
        return bool(self.merchant_id and self.merchant_id != PLACEHOLDER_MERCHANT)

    def _should_call_zarinpal(self) -> bool:
        if self.use_online_sandbox and self.merchant_id:
            return True
        return (not self.is_sandbox) and self._has_real_merchant()

    def build_start_pay_url(self, authority: str, callback_url: str) -> str:
        """Builds redirect URL for either local offline sandbox or official Zarinpal StartPay."""
        if authority.startswith("SBX-AUTH-") and self.is_sandbox:
            return (
                f"https://gateway.shaparak.ir/payment/process"
                f"?token={authority}&redirect={callback_url}&Authority={authority}&Status=OK"
            )
        return f"{self.start_pay_base_url}/{authority}"

    async def request_payment(
        self,
        amount_tomans: int,
        callback_url: str,
        description: str,
        mobile: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Requests a payment authority token from Zarinpal v4 API."""
        if amount_tomans < MIN_AMOUNT_TOMANS:
            if not self.is_sandbox or self.use_online_sandbox:
                raise AppException(
                    message=f"حداقل مبلغ قابل پرداخت در درگاه زرین‌پال {MIN_AMOUNT_TOMANS:,} تومان (۱۰٬۰۰۰ ریال) است.",
                    code="PAYMENT_AMOUNT_TOO_LOW",
                    status_code=400,
                )

        amount_rials = int(amount_tomans) * 10  # Zarinpal v4 operates in Rials

        if self._should_call_zarinpal():
            payload: Dict[str, Any] = {
                "merchant_id": self.merchant_id,
                "amount": amount_rials,
                "callback_url": callback_url,
                "description": description,
            }
            clean_mobile = (mobile or "").strip()
            if clean_mobile:
                payload["metadata"] = {"mobile": clean_mobile}

            try:
                res = await self._post_zarinpal_async("request.json", payload)
            except PaymentGatewayClientError:
                raise
            except (httpx.HTTPError, TimeoutError, OSError) as exc:
                logger.error("Zarinpal API connection failed: %s", exc)
                raise AppException(
                    message="خطا در ارتباط با درگاه پرداخت بانکی. لطفاً لحظاتی دیگر مجدداً تلاش فرمایید.",
                    code="PAYMENT_GATEWAY_NETWORK_ERROR",
                    status_code=502,
                )

            data = _extract_data_dict(res)
            code = data.get("code")
            authority = str(data.get("authority") or "").strip()
            if res.get("errors") or code != 100 or not authority:
                err_detail = _extract_error_message(res) or f"کد خطا: {code}"
                logger.error("Zarinpal payment request rejected: %s", res.get("errors") or data)
                raise AppException(
                    message=f"خطا در ایجاد تراکنش درگاه زرین‌پال: {err_detail}",
                    code="PAYMENT_GATEWAY_REJECTED",
                    status_code=502,
                )

            return {
                "success": True,
                "payment_token": authority,
                "gateway_redirect_url": self.build_start_pay_url(authority, callback_url),
                "amount": amount_tomans,
            }

        if not self.is_sandbox:
            raise AppException(
                message="درگاه پرداخت عملیاتی پیکربندی نشده است و حالت آزمایشی در محیط تولید غیرفعال است.",
                code="PAYMENT_GATEWAY_NOT_CONFIGURED",
                status_code=503,
            )

        return self._fallback_request(amount_tomans, callback_url)

    async def verify_payment(self, authority: str, amount_tomans: int) -> Dict[str, Any]:
        """Verifies a payment authority upon return from Zarinpal v4 gateway."""
        if not authority or not isinstance(authority, str):
            return {
                "success": False,
                "reference_id": "",
                "amount": amount_tomans,
                "card_mask": "",
                "message": "شناسه پرداخت ارائه نشده یا نامعتبر است.",
            }

        amount_rials = int(amount_tomans) * 10

        if authority.startswith("SBX-AUTH-"):
            if not self.is_sandbox:
                return {
                    "success": False,
                    "reference_id": "",
                    "amount": amount_tomans,
                    "card_mask": "",
                    "message": "استفاده از شناسه آزمایشی شبیه‌ساز در محیط عملیاتی مجاز نیست.",
                }
            return {
                "success": True,
                "reference_id": f"REF-{abs(hash(authority)) % 1000000000}",
                "amount": amount_tomans,
                "card_mask": "6037-99**-****-1403",
            }

        if self._should_call_zarinpal():
            payload = {
                "merchant_id": self.merchant_id,
                "amount": amount_rials,
                "authority": authority,
            }
            try:
                res = await self._post_zarinpal_async("verify.json", payload)
            except PaymentGatewayClientError as client_exc:
                # HTTP 4xx is a deterministic rejection, not a retryable network error
                logger.warning("Zarinpal verify 4xx rejection (non-retryable): %s", client_exc.message)
                return {
                    "success": False,
                    "reference_id": "",
                    "amount": amount_tomans,
                    "card_mask": "",
                    "message": client_exc.message,
                }
            except (httpx.HTTPError, TimeoutError, OSError) as net_exc:
                # 5xx / timeout / transport failures are retryable so caller resets verifying -> pending
                logger.error("Zarinpal verify network error (retryable): %s", net_exc)
                raise

            data = _extract_data_dict(res)
            code = data.get("code")
            if not res.get("errors") and code in (100, 101):
                raw_ref_id = data.get("ref_id")
                if raw_ref_id is None or str(raw_ref_id).strip() == "":
                    logger.error("Zarinpal verify returned code %s without ref_id: %s", code, data)
                    return {
                        "success": False,
                        "reference_id": "",
                        "amount": amount_tomans,
                        "card_mask": "",
                        "message": "پاسخ درگاه بانکی فاقد کد پیگیری معتبر است.",
                    }
                # Store masked card_pan (16 chars like 502229******5995), never 64-char SHA-256 card_hash
                card_pan = str(data.get("card_pan") or "").strip()[:50]
                return {
                    "success": True,
                    "reference_id": str(raw_ref_id).strip(),
                    "amount": amount_tomans,
                    "card_mask": card_pan,
                    "code": code,
                    "already_verified": code == 101,
                }

            err_detail = _extract_error_message(res) or f"کد: {code}"
            logger.warning("Zarinpal payment verification rejected. Code: %s, Errors: %s", code, res.get("errors"))
            return {
                "success": False,
                "reference_id": "",
                "amount": amount_tomans,
                "card_mask": "",
                "message": f"تراکنش توسط بانک تأیید نشد ({err_detail}).",
            }

        if self.is_sandbox:
            return {
                "success": True,
                "reference_id": f"REF-FALLBACK-{abs(hash(authority)) % 1000000}",
                "amount": amount_tomans,
                "card_mask": "6037-99**-****-1403",
            }

        return {
            "success": False,
            "reference_id": "",
            "amount": amount_tomans,
            "card_mask": "",
            "message": "شناسه پرداخت برای محیط عملیاتی نامعتبر است.",
        }

    def _fallback_request(self, amount_tomans: int, callback_url: str) -> Dict[str, Any]:
        if not self.is_sandbox:
            raise AppException(
                message="تولید توکن آزمایشی در محیط عملیاتی امکان‌پذیر نیست.",
                code="PAYMENT_GATEWAY_NOT_CONFIGURED",
                status_code=503,
            )
        authority = f"SBX-AUTH-{uuid.uuid4().hex[:12]}"
        return {
            "success": True,
            "payment_token": authority,
            "gateway_redirect_url": self.build_start_pay_url(authority, callback_url),
            "amount": amount_tomans,
        }

    async def _post_zarinpal_async(self, endpoint: str, payload: dict) -> dict:
        url = f"{self.api_base_url}/{endpoint}"
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, json=payload, headers=headers)

        # Parse JSON safely even on 4xx/5xx responses
        try:
            body = resp.json()
        except ValueError:
            body = None

        if 400 <= resp.status_code < 500:
            detail = _extract_error_message(body) or f"HTTP {resp.status_code}"
            raise PaymentGatewayClientError(
                message=f"درخواست توسط درگاه زرین‌پال رد شد: {detail}",
                status_code=502,
            )

        if resp.status_code >= 500:
            raise httpx.HTTPStatusError(
                f"Zarinpal server error HTTP {resp.status_code}",
                request=resp.request,
                response=resp,
            )

        if not isinstance(body, dict):
            raise PaymentGatewayClientError(
                message="پاسخ دریافتی از درگاه زرین‌پال ساختار معتبر ندارد.",
                status_code=502,
            )

        return body


payment_gateway = PaymentGatewayService()
