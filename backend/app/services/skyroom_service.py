# -*- coding: utf-8 -*-
"""
Skyroom Webservice Integration Service:
Complies with official Skyroom API documentation:
https://data.skyroom.online/help/webservice.html

Provides:
- Direct one-click authenticated room entry (createLoginUrl)
- Virtual classroom room inspection & listing (getRooms, getRoom)
- Automated student & admin access levels (1: student, 2: presenter, 3: operator/admin)
- Resilient network error & timeout handling with clean fallback
"""
import asyncio
import logging
from typing import Dict, Any, Optional, List, Union
import httpx

from backend.app.core.config import settings
from backend.app.core.redis_client import redis_service

logger = logging.getLogger("platform.skyroom")


def compute_login_url_cache_ttl(skyroom_ttl: int) -> int:
    """Returns a Redis TTL strictly shorter than Skyroom's link TTL so expired URLs are never served."""
    ttl = int(skyroom_ttl or 0)
    if ttl <= 1:
        return 0
    if ttl <= 60:
        return max(1, ttl - 10) if ttl > 10 else ttl - 1
    return min(ttl - 60, int(ttl * 0.85))


class SkyroomService:
    BASE_URL = "https://www.skyroom.online/skyroom/api"

    @property
    def api_key(self) -> str:
        return (getattr(settings, "SKYROOM_API_KEY", "") or "").strip()

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and len(self.api_key) > 10)

    def _mask_secret(self, text: Any) -> str:
        raw = str(text or "")
        key = self.api_key
        if key:
            raw = raw.replace(key, "[REDACTED]")
        return raw

    def _get_api_url(self) -> str:
        return f"{self.BASE_URL}/{self.api_key}"

    async def _cache_get(self, key: str) -> Optional[str]:
        try:
            return await redis_service.get(key)
        except Exception as exc:
            logger.warning("Skyroom Redis cache read skipped for %s: %s", key, self._mask_secret(exc))
            return None

    async def _cache_set(self, key: str, value: str, ttl_seconds: int) -> None:
        if ttl_seconds <= 0:
            return
        try:
            await redis_service.set(key, value, ex=int(ttl_seconds))
        except Exception as exc:
            logger.warning("Skyroom Redis cache write skipped for %s: %s", key, self._mask_secret(exc))

    async def _post_action(
        self,
        action: str,
        params: Optional[Dict[str, Any]] = None,
        *,
        retry_on_503: bool = False,
    ) -> Dict[str, Any]:
        """
        Sends a standard POST request to Skyroom API.
        All Skyroom responses return HTTP 200 with { ok: bool, result/error_message }.
        HTTP 503 indicates rate limiting (500 req/min) or temporary overload.
        """
        if not self.is_configured:
            return {
                "ok": False,
                "error_code": 11,
                "error_message": "کلید وب‌سرویس اسکای‌روم در تنظیمات سامانه پیکربندی نشده است.",
            }

        payload: Dict[str, Any] = {"action": action}
        if params is not None:
            payload["params"] = params

        max_attempts = 2 if retry_on_503 else 1
        for attempt in range(1, max_attempts + 1):
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    res = await client.post(
                        self._get_api_url(),
                        json=payload,
                        headers={"Content-Type": "application/json", "Accept": "application/json"},
                    )
                if res.status_code == 200:
                    data = res.json()
                    if not data.get("ok"):
                        logger.warning(
                            "Skyroom action '%s' failed: [%s] %s",
                            action,
                            data.get("error_code"),
                            self._mask_secret(data.get("error_message")),
                        )
                    return data
                if res.status_code == 503:
                    raw_retry = (res.headers.get("Retry-After") or "").strip()
                    retry_after = int(raw_retry) if raw_retry.isdigit() else 5
                    retry_after = max(1, min(retry_after, 60))
                    logger.warning(
                        "Skyroom rate limit / HTTP 503 for action '%s' (attempt %d/%d, retry_after=%ds)",
                        action,
                        attempt,
                        max_attempts,
                        retry_after,
                    )
                    if retry_on_503 and attempt < max_attempts:
                        await asyncio.sleep(min(retry_after, 2))
                        continue
                    return {
                        "ok": False,
                        "error_code": 503,
                        "rate_limited": True,
                        "retry_after_seconds": retry_after,
                        "error_message": "محدودیت نرخ یا شلوغی موقت وب‌سرویس اسکای‌روم رخ داد. لطفاً لحظاتی دیگر تلاش فرمایید.",
                    }
                logger.error("Skyroom server returned HTTP %s for action %s", res.status_code, action)
                return {
                    "ok": False,
                    "error_code": res.status_code,
                    "error_message": f"خطای سرور اسکای‌روم (کد وضعیت: {res.status_code})",
                }
            except Exception as exc:
                safe_err = self._mask_secret(exc)
                logger.warning("Skyroom API connection error: %s", safe_err)
                return {
                    "ok": False,
                    "error_code": 500,
                    "error_message": f"خطا در برقراری ارتباط با وب‌سرویس اسکای‌روم: {safe_err}",
                }
        return {
            "ok": False,
            "error_code": 503,
            "rate_limited": True,
            "retry_after_seconds": 5,
            "error_message": "محدودیت نرخ یا شلوغی موقت وب‌سرویس اسکای‌روم رخ داد.",
        }

    async def resolve_room_id(self, room_id: Union[int, str], *, room_cache_ttl: int = 3600) -> Union[int, str]:
        """Resolves a room slug to numeric Skyroom room_id using Redis cache to avoid getRoom rate limits."""
        raw_room = str(room_id).strip()
        if raw_room.isdigit():
            return int(raw_room)

        cache_key = f"skyroom:room_id:{raw_room.lower()}"
        cached = await self._cache_get(cache_key)
        if cached and cached.isdigit():
            return int(cached)

        room_lookup = await self.get_room(name=raw_room)
        if room_lookup.get("ok") and isinstance(room_lookup.get("result"), dict):
            cand_id = room_lookup["result"].get("id")
            if cand_id is not None and str(cand_id).isdigit():
                await self._cache_set(cache_key, str(cand_id), room_cache_ttl)
                return int(cand_id)
        return raw_room

    async def create_login_url(
        self,
        room_id: Union[int, str],
        user_id: str,
        nickname: str,
        access: int = 1,
        concurrent: int = 1,
        language: str = "fa",
        ttl: int = 3600,
        *,
        use_cache: bool = True,
    ) -> Dict[str, Any]:
        """
        Generates (or retrieves from Redis) a direct one-click authenticated entry URL.
        Callers MUST verify the user's current course enrollment/authorization BEFORE calling this.
        The Redis TTL is always strictly shorter than Skyroom's link TTL.
        """
        clean_user_id = str(user_id).replace(" ", "_").replace("-", "")[:32]
        clean_nickname = (nickname or "دانشجوی حیات").strip()[:128]
        parsed_room_id = await self.resolve_room_id(room_id)
        cache_ttl = compute_login_url_cache_ttl(ttl)
        login_cache_key = f"skyroom:login_url:{parsed_room_id}:{clean_user_id}:{int(access)}:{int(concurrent)}"

        if use_cache and cache_ttl > 0:
            cached_url = await self._cache_get(login_cache_key)
            if cached_url:
                return {"ok": True, "result": cached_url, "cached": True}

        params: Dict[str, Any] = {
            "room_id": parsed_room_id,
            "user_id": clean_user_id,
            "nickname": clean_nickname,
            "access": access,
            "concurrent": concurrent,
            "language": language,
            "ttl": ttl,
        }
        res = await self._post_action("createLoginUrl", params, retry_on_503=False)
        if res.get("ok") and res.get("result") and use_cache and cache_ttl > 0:
            await self._cache_set(login_cache_key, str(res["result"]), cache_ttl)
        return res

    async def get_rooms(self) -> Dict[str, Any]:
        """Returns list of all active virtual classrooms in Skyroom account."""
        return await self._post_action("getRooms", retry_on_503=True)

    async def get_room(self, room_id: Optional[int] = None, name: Optional[str] = None) -> Dict[str, Any]:
        """Returns metadata for a specific virtual classroom by ID or Latin name."""
        params: Dict[str, Any] = {}
        if room_id is not None:
            params["room_id"] = room_id
        elif name:
            params["name"] = name
        return await self._post_action("getRoom", params, retry_on_503=True)

    async def get_services(self) -> Dict[str, Any]:
        """Returns active Skyroom subscription services and quota usage."""
        return await self._post_action("getServices", retry_on_503=True)


skyroom_service = SkyroomService()
