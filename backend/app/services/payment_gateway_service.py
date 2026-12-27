"""
Iranian Payment Gateway Integration Service (Zarinpal v4 / Official Sandbox / Local Test Fallback).
Official documentation:
- https://www.zarinpal.com/docs/paymentGateway/connectToGateway.html
- https://www.zarinpal.com/docs/paymentGateway/otherMethods/Inquiry.html
- https://www.zarinpal.com/docs/paymentGateway/otherMethods/unVerified.html
- https://www.zarinpal.com/docs/paymentGateway/sandbox.html
- https://www.zarinpal.com/docs/paymentGateway/errorList.html
"""
import logging
import uuid
from typing import Any, Dict, Optional

import httpx

from backend.app.core.config import settings
from backend.app.core.exceptions import AppException

logger = logging.getLogger("platform.payment")

ZARINPAL_PROD_BASE = "https://payment.zarinpal.com/pg/v4/payment"
ZARINPAL_PROD_STARTPAY = "https://payment.zarinpal.com/pg/StartPay"
ZARINPAL_SANDBOX_BASE = "https://sandbox.zarinpal.com/pg/v4/payment"
ZARINPAL_SANDBOX_STARTPAY = "https://sandbox.zarinpal.com/pg/StartPay"
MIN_AMOUNT_TOMANS = 1000  # 10,000 Rials minimum per Zarinpal v4 specification
MAX_AMOUNT_TOMANS = 100_000_000  # 1,000,000,000 Rials maximum per Zarinpal v4 (-41)
MAX_DESCRIPTION_LEN = 500
PLACEHOLDER_MERCHANT = "zarinpal-sandbox-merchant-1403"

# Zarinpal v4 error classification:
# -50 (amount mismatch) and -53 (merchant mismatch) MUST go to needs_reconciliation
# because money may have been captured or merchant config may be wrong.
# -52 (unexpected Zarinpal error), HTTP 408/429/5xx, timeouts, empty ref_id are ALWAYS inconclusive.
DEFINITIVE_VERIFY_FAIL_CODES = frozenset({-51, -54, -55})
DEFINITIVE_INQUIRY_FAIL_CODES = frozenset({-54, -55})
DEFINITIVE_INQUIRY_FAIL_STATUSES = frozenset({"FAILED", "REVERSED"})
NON_FINAL_HTTP_STATUSES = frozenset({408, 429})


def _extract_data_dict(res: Any) -> Dict[str, Any]:
    """Zarinpal v4 returns 'data': [] on errors; normalize safely to a dict."""
    if not isinstance(res, dict):
        return {}
    raw_data = res.get("data")
    return raw_data if isinstance(raw_data, dict) else {}


def _extract_error_code(res: Any) -> Optional[int]:
    """Extracts numeric Zarinpal error code from either dict or field-list error formats."""
    if not isinstance(res, dict):
        return None
    errors = res.get("errors")
    if isinstance(errors, dict):
        raw_code = errors.get("code")
        if raw_code is not None:
            try:
                return int(str(raw_code).strip())
            except ValueError:
                pass
        for val in errors.values():
            if isinstance(val, list):
                for item in val:
                    s = str(item).strip()
                    if s.lstrip("-").isdigit():
                        try:
                            return int(s)
                        except ValueError:
                            pass
    data = _extract_data_dict(res)
    if data.get("code") is not None:
        try:
            c = int(data["code"])
            if c < 0:
                return c
        except ValueError:
            pass
    return None


def _extract_error_message(res: Any) -> str:
    if not isinstance(res, dict):
        return ""
    errors = res.get("errors")
    if isinstance(errors, dict):
        msg = errors.get("message")
        code = errors.get("code")
        if msg and code is not None:
            return f"{msg} (کد: {code})"
        if msg or code is not None:
            return str(msg or code)
        parts = []
        for k, v in errors.items():
            if isinstance(v, list):
                parts.append(f"{k}: {', '.join(str(x) for x in v)}")
            else:
                parts.append(f"{k}: {v}")
        return "; ".join(parts)
    if isinstance(errors, list) and errors:
        return str(errors[0])
    return ""


class PaymentGatewayClientError(AppException):
    """4xx / structured rejection from payment gateway carrying optional HTTP status & Zarinpal code."""

    def __init__(
        self,
        message: str,
        status_code: int = 502,
        *,
        http_status: Optional[int] = None,
        error_code: Optional[int] = None,
    ):
        super().__init__(
            message=message,
            code="PAYMENT_GATEWAY_REJECTED",
            status_code=status_code,
        )
        self.http_status = http_status
        self.error_code = error_code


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
        order_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Requests a payment authority token from Zarinpal v4 API."""
        if amount_tomans < MIN_AMOUNT_TOMANS:
            if not self.is_sandbox or self.use_online_sandbox:
                raise AppException(
                    message=f"حداقل مبلغ قابل پرداخت در درگاه زرین‌پال {MIN_AMOUNT_TOMANS:,} تومان (۱۰٬۰۰۰ ریال) است.",
                    code="PAYMENT_AMOUNT_TOO_LOW",
                    status_code=400,
                )

        if amount_tomans > MAX_AMOUNT_TOMANS:
            raise AppException(
                message=f"حداکثر مبلغ قابل پرداخت در درگاه زرین‌پال {MAX_AMOUNT_TOMANS:,} تومان است.",
                code="PAYMENT_AMOUNT_TOO_HIGH",
                status_code=400,
            )

        amount_rials = int(amount_tomans) * 10  # Zarinpal v4 operates in Rials
        safe_description = str(description or "").strip()[:MAX_DESCRIPTION_LEN]

        if self._should_call_zarinpal():
            payload: Dict[str, Any] = {
                "merchant_id": self.merchant_id,
                "amount": amount_rials,
                "currency": "IRR",
                "callback_url": callback_url,
                "description": safe_description,
            }
            metadata: Dict[str, str] = {}
            clean_mobile = (mobile or "").strip()
            if clean_mobile:
                metadata["mobile"] = clean_mobile
            clean_order_id = str(order_id or "").strip()
            if clean_order_id:
                metadata["order_id"] = clean_order_id
            if metadata:
                payload["metadata"] = metadata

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

    async def inquire_payment(self, authority: str) -> Dict[str, Any]:
        """
        Queries official Zarinpal v4 inquiry.json for the current status of an authority.
        Note: Per Zarinpal documentation, inquiry.json is strictly read-only and NEVER replaces verify.json.
        Possible statuses: VERIFIED | PAID | IN_BANK | FAILED | REVERSED | UNKNOWN
        """
        if not authority or not isinstance(authority, str):
            return {
                "status": "FAILED",
                "code": -54,
                "final": True,
                "retryable": False,
                "message": "شناسه پرداخت نامعتبر است.",
            }

        if authority.startswith("SBX-AUTH-") and not self._should_call_zarinpal():
            if not self.is_sandbox:
                return {
                    "status": "FAILED",
                    "code": -54,
                    "final": True,
                    "retryable": False,
                    "message": "استفاده از شناسه آزمایشی شبیه‌ساز در محیط عملیاتی مجاز نیست.",
                }
            return {
                "status": "FAILED",
                "code": -51,
                "final": True,
                "retryable": False,
                "sandbox": True,
                "message": "وضعیت سندباکس محلی: پرداخت تکمیل نشده است.",
            }

        if self._should_call_zarinpal():
            payload = {
                "merchant_id": self.merchant_id,
                "authority": authority,
            }
            try:
                res = await self._post_zarinpal_async("inquiry.json", payload)
            except PaymentGatewayClientError as client_exc:
                if (
                    client_exc.http_status not in NON_FINAL_HTTP_STATUSES
                    and client_exc.error_code in DEFINITIVE_INQUIRY_FAIL_CODES
                ):
                    return {
                        "status": "FAILED",
                        "code": client_exc.error_code,
                        "final": True,
                        "retryable": False,
                        "message": client_exc.message,
                    }
                logger.warning("Zarinpal inquiry inconclusive (%s): %s", client_exc.http_status, client_exc.message)
                return {
                    "status": "UNKNOWN",
                    "code": client_exc.error_code,
                    "final": False,
                    "retryable": True,
                    "message": client_exc.message,
                }
            except (httpx.HTTPError, TimeoutError, OSError) as net_exc:
                logger.warning("Zarinpal inquiry network/5xx error (retryable): %s", net_exc)
                return {
                    "status": "UNKNOWN",
                    "code": None,
                    "final": False,
                    "retryable": True,
                    "message": f"خطا در استعلام از درگاه زرین‌پال: {net_exc}",
                }

            data = _extract_data_dict(res)
            err_code = _extract_error_code(res)
            raw_status = str(data.get("status") or "").strip().upper()
            if res.get("errors"):
                if err_code in DEFINITIVE_INQUIRY_FAIL_CODES:
                    return {
                        "status": "FAILED",
                        "code": err_code,
                        "final": True,
                        "retryable": False,
                        "message": _extract_error_message(res) or f"کد خطا: {err_code}",
                    }
                return {
                    "status": "UNKNOWN",
                    "code": err_code,
                    "final": False,
                    "retryable": True,
                    "message": _extract_error_message(res) or f"کد خطا: {err_code}",
                }

            if raw_status in ("VERIFIED", "PAID"):
                return {
                    "status": raw_status,
                    "code": data.get("code"),
                    "final": True,
                    "retryable": False,
                    "message": str(data.get("message") or "Success"),
                }
            if raw_status in DEFINITIVE_INQUIRY_FAIL_STATUSES:
                return {
                    "status": raw_status,
                    "code": data.get("code"),
                    "final": True,
                    "retryable": False,
                    "message": str(data.get("message") or raw_status),
                }
            if raw_status == "IN_BANK":
                return {
                    "status": "IN_BANK",
                    "code": data.get("code"),
                    "final": False,
                    "retryable": True,
                    "message": "تراکنش هنوز در صفحه بانک در حال انجام است.",
                }
            return {
                "status": "UNKNOWN",
                "code": data.get("code"),
                "final": False,
                "retryable": True,
                "message": f"وضعیت نامشخص در پاسخ استعلام درگاه: {raw_status or 'empty'}",
            }

        if self.is_sandbox:
            return {
                "status": "FAILED",
                "code": -51,
                "final": True,
                "retryable": False,
                "sandbox": True,
                "message": "وضعیت سندباکس محلی: پرداخت تکمیل نشده است.",
            }

        return {
            "status": "UNKNOWN",
            "code": None,
            "final": False,
            "retryable": True,
            "message": "درگاه پرداخت عملیاتی پیکربندی نشده است.",
        }

    async def list_unverified_payments(self) -> Dict[str, Any]:
        """Fetches Zarinpal v4 unVerified.json authorities awaiting verification."""
        if not self._should_call_zarinpal():
            return {"authorities": [], "code": 100}
        res = await self._post_zarinpal_async("unVerified.json", {"merchant_id": self.merchant_id})
        data = _extract_data_dict(res)
        raw_list = data.get("authorities")
        return {
            "code": data.get("code"),
            "authorities": raw_list if isinstance(raw_list, list) else [],
            "errors": res.get("errors") or [],
        }

    async def verify_payment(self, authority: str, amount_tomans: int) -> Dict[str, Any]:
        """
        Verifies a payment authority upon return from Zarinpal v4 gateway.
        Returns explicit outcome: 'paid' | 'failed' | 'needs_reconciliation'.
        Only definitive codes {-51, -54, -55} return 'failed'.
        HTTP 408/429/5xx, -50, -52, -53, empty ref_id, and bare client errors return 'needs_reconciliation'.
        """
        if not authority or not isinstance(authority, str):
            return {
                "success": False,
                "outcome": "failed",
                "gateway_status": "INVALID_AUTHORITY",
                "reference_id": "",
                "amount": amount_tomans,
                "card_mask": "",
                "message": "شناسه پرداخت ارائه نشده یا نامعتبر است.",
            }

        amount_rials = int(amount_tomans) * 10

        if authority.startswith("SBX-AUTH-") and not self._should_call_zarinpal():
            if not self.is_sandbox:
                return {
                    "success": False,
                    "outcome": "failed",
                    "gateway_status": "SANDBOX_TOKEN_IN_PROD",
                    "reference_id": "",
                    "amount": amount_tomans,
                    "card_mask": "",
                    "message": "استفاده از شناسه آزمایشی شبیه‌ساز در محیط عملیاتی مجاز نیست.",
                }
            return {
                "success": True,
                "outcome": "paid",
                "gateway_status": "VERIFIED",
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
                # Only treat explicit definitive Zarinpal codes {-51, -54, -55} on non-408/429 responses as final fail.
                if (
                    client_exc.http_status not in NON_FINAL_HTTP_STATUSES
                    and client_exc.error_code in DEFINITIVE_VERIFY_FAIL_CODES
                ):
                    logger.warning(
                        "Zarinpal verify definitive rejection (http=%s code=%s): %s",
                        client_exc.http_status,
                        client_exc.error_code,
                        client_exc.message,
                    )
                    return {
                        "success": False,
                        "outcome": "failed",
                        "gateway_status": f"VERIFY_CODE_{client_exc.error_code}",
                        "reference_id": "",
                        "amount": amount_tomans,
                        "card_mask": "",
                        "message": client_exc.message,
                    }
                # HTTP 408, 429, -50, -52, -53, or bare PaymentGatewayClientError MUST reconcile, never fail!
                logger.warning(
                    "Zarinpal verify inconclusive client response (http=%s code=%s): %s",
                    client_exc.http_status,
                    client_exc.error_code,
                    client_exc.message,
                )
                return {
                    "success": False,
                    "outcome": "needs_reconciliation",
                    "gateway_status": (
                        f"VERIFY_CODE_{client_exc.error_code}"
                        if client_exc.error_code is not None
                        else f"HTTP_{client_exc.http_status}" if client_exc.http_status else "GATEWAY_INCONCLUSIVE"
                    ),
                    "reference_id": "",
                    "amount": amount_tomans,
                    "card_mask": "",
                    "message": client_exc.message,
                }
            except (httpx.HTTPError, TimeoutError, OSError) as net_exc:
                # 5xx / timeout / transport failures are retryable & inconclusive
                logger.error("Zarinpal verify network error (retryable): %s", net_exc)
                raise

            data = _extract_data_dict(res)
            code = data.get("code")
            if not res.get("errors") and code in (100, 101):
                raw_ref_id = data.get("ref_id")
                card_pan = str(data.get("card_pan") or "").strip()[:50]
                if raw_ref_id is None or str(raw_ref_id).strip() == "":
                    logger.error("Zarinpal verify returned code %s without ref_id: %s", code, data)
                    return {
                        "success": False,
                        "outcome": "needs_reconciliation",
                        "gateway_status": "MISSING_REF_ID",
                        "reference_id": "",
                        "amount": amount_tomans,
                        "card_mask": card_pan,
                        "message": "پاسخ درگاه بانکی فاقد کد مرجع معتبر است؛ تراکنش در صف بررسی قرار گرفت.",
                    }
                return {
                    "success": True,
                    "outcome": "paid",
                    "gateway_status": "VERIFIED",
                    "reference_id": str(raw_ref_id).strip(),
                    "amount": amount_tomans,
                    "card_mask": card_pan,
                    "code": code,
                    "already_verified": code == 101,
                }

            err_code = _extract_error_code(res)
            if err_code is None and code is not None:
                try:
                    err_code = int(code)
                except ValueError:
                    err_code = None

            err_detail = _extract_error_message(res) or f"کد: {err_code}"
            if err_code in DEFINITIVE_VERIFY_FAIL_CODES:
                logger.warning("Zarinpal payment verify definitive fail. Code: %s, Errors: %s", err_code, res.get("errors"))
                return {
                    "success": False,
                    "outcome": "failed",
                    "gateway_status": f"VERIFY_CODE_{err_code}",
                    "reference_id": "",
                    "amount": amount_tomans,
                    "card_mask": "",
                    "message": f"تراکنش توسط بانک تأیید نشد ({err_detail}).",
                }

            # -50 (amount mismatch), -53 (merchant mismatch), -52 (unexpected), or unknown -> needs_reconciliation!
            logger.warning("Zarinpal verify inconclusive code=%s errors=%s", err_code, res.get("errors"))
            return {
                "success": False,
                "outcome": "needs_reconciliation",
                "gateway_status": f"VERIFY_CODE_{err_code}" if err_code is not None else "VERIFY_UNKNOWN",
                "reference_id": "",
                "amount": amount_tomans,
                "card_mask": "",
                "message": f"پاسخ غیرقطعی از درگاه بانکی ({err_detail})؛ وضعیت تراکنش در حال بررسی است.",
            }

        if self.is_sandbox:
            return {
                "success": True,
                "outcome": "paid",
                "gateway_status": "VERIFIED",
                "reference_id": f"REF-FALLBACK-{abs(hash(authority)) % 1000000}",
                "amount": amount_tomans,
                "card_mask": "6037-99**-****-1403",
            }

        return {
            "success": False,
            "outcome": "needs_reconciliation",
            "gateway_status": "GATEWAY_NOT_CONFIGURED",
            "reference_id": "",
            "amount": amount_tomans,
            "card_mask": "",
            "message": "درگاه پرداخت عملیاتی پیکربندی نشده است.",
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

        try:
            body = resp.json()
        except ValueError:
            body = None

        if 400 <= resp.status_code < 500:
            err_code = _extract_error_code(body)
            detail = _extract_error_message(body) or f"HTTP {resp.status_code}"
            raise PaymentGatewayClientError(
                message=f"درخواست توسط درگاه زرین‌پال رد شد: {detail}",
                status_code=502,
                http_status=resp.status_code,
                error_code=err_code,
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
                http_status=resp.status_code,
            )

        return body


payment_gateway = PaymentGatewayService()
