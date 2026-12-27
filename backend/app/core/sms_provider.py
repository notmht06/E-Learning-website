"""
Iranian SMS Gateway Provider Adapter (Kavenegar + SMS.ir + Development Console Fallback).
Complies with BACKEND_SYSTEM_DESIGN.md (Security Guardian & Reliability Engine).
"""
import asyncio
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict
from backend.app.core.config import settings

logger = logging.getLogger("platform.sms")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("[%(levelname)s] %(name)s: %(message)s"))
    logger.addHandler(_h)
    logger.setLevel(logging.INFO)
    logger.propagate = False


class SMSProviderService:
    def __init__(self):
        self.last_sent: Dict[str, str] = {}
        self.send_count: Dict[str, int] = {}

    async def send_otp_sms(self, phone: str, code: str) -> Dict[str, Any]:
        """
        Dispatches a 6-digit verification code via Kavenegar Lookup or SMS.ir Verify API
        in production, or logs it cleanly in development mode.
        Fails closed in production when no live SMS provider is configured.
        """
        self.last_sent[phone] = code
        self.send_count[phone] = self.send_count.get(phone, 0) + 1
        provider = (settings.SMS_PROVIDER or "console").strip().lower()

        if provider == "smsir" and settings.SMSIR_API_KEY and settings.SMSIR_OTP_TEMPLATE_ID:
            return await asyncio.to_thread(self._send_smsir_verify, phone, code)

        if provider == "kavenegar" and settings.KAVENEGAR_API_KEY:
            return await asyncio.to_thread(self._send_kavenegar_lookup, phone, code)

        if settings.ENVIRONMENT == "production" or settings.OTP_MODE == "production":
            logger.error("OTP SMS provider '%s' is not configured in production; refusing console fallback for %s.", provider, phone)
            return {
                "dispatched": False,
                "provider": "unconfigured",
                "phone": phone,
                "error": "SMS provider is not configured in production.",
            }

        logger.info("[SMS-DEV] OTP code for %s is %s", phone, code)
        return {
            "dispatched": True,
            "provider": "console",
            "phone": phone,
        }

    def _send_smsir_verify(self, phone: str, code: str) -> Dict[str, Any]:
        url = "https://api.sms.ir/v1/send/verify"
        try:
            template_id = int(str(settings.SMSIR_OTP_TEMPLATE_ID).strip())
        except ValueError:
            logger.error("Invalid SMSIR_OTP_TEMPLATE_ID: %r", settings.SMSIR_OTP_TEMPLATE_ID)
            return {
                "dispatched": False,
                "provider": "smsir",
                "error": "SMSIR_OTP_TEMPLATE_ID must be a numeric template ID.",
            }

        param_name = (settings.SMSIR_OTP_PARAM_NAME or "CODE").strip()
        payload = json.dumps({
            "mobile": phone,
            "templateId": template_id,
            "parameters": [{"name": param_name, "value": str(code)}],
        }).encode("utf-8")
        try:
            req = urllib.request.Request(
                url,
                data=payload,
                method="POST",
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "x-api-key": settings.SMSIR_API_KEY.strip(),
                },
            )
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                status_code = resp.getcode()
                raw_body = resp.read().decode("utf-8", errors="ignore")
            parsed = json.loads(raw_body) if raw_body else {}
            ok = status_code == 200 and parsed.get("status") == 1
            msg_id = (parsed.get("data") or {}).get("messageId") if isinstance(parsed, dict) and isinstance(parsed.get("data"), dict) else None
            if ok:
                logger.info(
                    "POST %s -> HTTP %s status=%s messageId=%s message=%s",
                    url,
                    status_code,
                    parsed.get("status"),
                    msg_id,
                    parsed.get("message"),
                )
            else:
                logger.error("POST %s rejected: HTTP %s body=%s", url, status_code, raw_body[:300])
            return {
                "dispatched": ok,
                "provider": "smsir",
                "phone": phone,
                "message": parsed.get("message") if isinstance(parsed, dict) else None,
            }
        except urllib.error.HTTPError as http_exc:
            err_body = http_exc.read().decode("utf-8", errors="ignore")[:300] if http_exc.fp else ""
            logger.error("POST %s failed: HTTP %s body=%s", url, http_exc.code, err_body)
            return {
                "dispatched": False,
                "provider": "smsir",
                "error": f"HTTP {http_exc.code}",
            }
        except Exception as exc:
            safe_msg = str(exc).replace(settings.SMSIR_API_KEY.strip(), "[REDACTED]") if settings.SMSIR_API_KEY else str(exc)
            logger.error("POST %s dispatch error: %s", url, safe_msg)
            return {
                "dispatched": False,
                "provider": "smsir",
                "error": safe_msg,
            }

    def _send_kavenegar_lookup(self, phone: str, code: str) -> Dict[str, Any]:
        url = (
            f"https://api.kavenegar.com/v1/{settings.KAVENEGAR_API_KEY}"
            f"/verify/lookup.json"
        )
        params = urllib.parse.urlencode(
            {
                "receptor": phone,
                "token": code,
                "template": settings.KAVENEGAR_TEMPLATE,
            }
        )
        try:
            req = urllib.request.Request(f"{url}?{params}", method="GET")
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                status_code = resp.getcode()
                raw_body = resp.read().decode("utf-8", errors="ignore")
            api_status = 200
            try:
                parsed = json.loads(raw_body) if raw_body else {}
                ret = parsed.get("return") if isinstance(parsed, dict) else None
                if isinstance(ret, dict) and "status" in ret:
                    api_status = int(ret["status"])
            except Exception:
                pass
            return {
                "dispatched": status_code == 200 and api_status == 200,
                "provider": "kavenegar",
                "phone": phone,
            }
        except Exception as exc:
            logger.error("Kavenegar SMS dispatch error for %s: %s", phone, exc)
            return {
                "dispatched": False,
                "provider": "kavenegar",
                "error": str(exc),
            }


sms_provider = SMSProviderService()
