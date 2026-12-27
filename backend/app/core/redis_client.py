"""
Redis and Distributed In-Memory Cache Service with Graceful Degradation.
Complies with BACKEND_SYSTEM_DESIGN.md (Performance Engine & Reliability Engine).
Provides sub-millisecond key-value caching, DRM token validation, and distributed rate limiting.
If Redis is unreachable or absent, automatically and silently degrades to an in-memory TTL store.
"""
import os
import time
import threading
import logging
from typing import Optional, Any, Dict, Tuple
from backend.app.core.config import settings
from backend.app.core.exceptions import AppException

logger = logging.getLogger("platform.redis")


class RedisUnavailableError(AppException):
    """Raised in production when Redis is unreachable (fail-closed; never falls back to worker memory)."""

    def __init__(self, message: str = "سرویس نشست و کد تأیید موقتاً در دسترس نیست. لطفاً لحظاتی دیگر تلاش فرمایید."):
        super().__init__(message=message, code="REDIS_UNAVAILABLE", status_code=503)

_RESERVE_ATTEMPT_LUA = """
local cur = tonumber(redis.call('GET', KEYS[1]) or '0')
local max_a = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if cur >= max_a then
  return {0, cur}
end
local next_v = redis.call('INCR', KEYS[1])
if next_v == 1 or redis.call('TTL', KEYS[1]) < 0 then
  redis.call('EXPIRE', KEYS[1], ttl)
end
return {1, next_v}
"""

_ACQUIRE_OTP_SLOT_LUA = """
local cd_ttl = redis.call('TTL', KEYS[1])
if cd_ttl > 0 then
  return {0, 'COOLDOWN', cd_ttl}
end
local daily_cur = tonumber(redis.call('GET', KEYS[2]) or '0')
local daily_max = tonumber(ARGV[2])
local daily_ttl = tonumber(ARGV[3])
if daily_cur >= daily_max then
  local rem = redis.call('TTL', KEYS[2])
  if rem < 0 then rem = daily_ttl end
  return {0, 'DAILY_LIMIT', rem}
end
local next_daily = redis.call('INCR', KEYS[2])
if next_daily == 1 or redis.call('TTL', KEYS[2]) < 0 then
  redis.call('EXPIRE', KEYS[2], daily_ttl)
end
redis.call('SET', KEYS[1], '1', 'EX', tonumber(ARGV[1]))
return {1, 'OK', next_daily}
"""


class InMemoryFallbackCache:
    """
    Local in-memory TTL cache fallback for non-production environments without an active Redis instance.
    Thread-safe via internal lock so atomic operations behave consistently with Redis Lua scripts.
    """
    def __init__(self):
        self._store: Dict[str, Tuple[Any, Optional[float]]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[str]:
        with self._lock:
            if key not in self._store:
                return None
            val, expires_at = self._store[key]
            if expires_at is not None and time.time() > expires_at:
                del self._store[key]
                return None
            return val

    def set(self, key: str, value: str, ex: Optional[int] = None) -> bool:
        with self._lock:
            expires_at = (time.time() + ex) if ex else None
            self._store[key] = (str(value), expires_at)
            return True

    def delete(self, key: str) -> bool:
        with self._lock:
            return self._store.pop(key, None) is not None

    def exists(self, key: str) -> bool:
        return self.get(key) is not None

    def ttl(self, key: str) -> int:
        with self._lock:
            if key not in self._store:
                return -2
            _, expires_at = self._store[key]
            if expires_at is None:
                return -1
            remaining = int(expires_at - time.time())
            if remaining <= 0:
                del self._store[key]
                return -2
            return remaining

    def atomic_reserve_attempt(self, key: str, max_attempts: int, ttl_seconds: int) -> Tuple[bool, int]:
        """Atomically reserves one attempt slot unless the counter has already reached max_attempts."""
        with self._lock:
            now = time.time()
            entry = self._store.get(key)
            cur = 0
            expires_at: Optional[float] = None
            if entry is not None:
                raw_val, exp = entry
                if exp is not None and now > exp:
                    del self._store[key]
                else:
                    try:
                        cur = int(raw_val)
                    except (TypeError, ValueError):
                        cur = 0
                    expires_at = exp
            if cur >= max_attempts:
                return False, cur
            next_v = cur + 1
            if expires_at is None or next_v == 1:
                expires_at = now + ttl_seconds
            self._store[key] = (str(next_v), expires_at)
            return True, next_v

    def acquire_otp_send_slot(
        self,
        cooldown_key: str,
        daily_key: str,
        cooldown_seconds: int,
        daily_limit: int,
        daily_window_seconds: int = 86400,
    ) -> Tuple[bool, str, int]:
        """Atomically enforces per-phone resend cooldown and rolling daily OTP send cap."""
        with self._lock:
            now = time.time()
            cd_entry = self._store.get(cooldown_key)
            if cd_entry is not None:
                _, cd_exp = cd_entry
                if cd_exp is None:
                    return False, "COOLDOWN", int(cooldown_seconds)
                rem = int(cd_exp - now)
                if rem > 0:
                    return False, "COOLDOWN", rem
                del self._store[cooldown_key]

            daily_entry = self._store.get(daily_key)
            daily_cur = 0
            daily_exp: Optional[float] = None
            if daily_entry is not None:
                raw_val, exp = daily_entry
                if exp is not None and now > exp:
                    del self._store[daily_key]
                else:
                    try:
                        daily_cur = int(raw_val)
                    except (TypeError, ValueError):
                        daily_cur = 0
                    daily_exp = exp
            if daily_cur >= daily_limit:
                rem = int(daily_exp - now) if daily_exp is not None else int(daily_window_seconds)
                return False, "DAILY_LIMIT", max(rem, 1)

            next_daily = daily_cur + 1
            if daily_exp is None or next_daily == 1:
                daily_exp = now + daily_window_seconds
            self._store[daily_key] = (str(next_daily), daily_exp)
            self._store[cooldown_key] = ("1", now + cooldown_seconds)
            return True, "OK", next_daily


class ResilientRedisService:
    def __init__(self):
        self.redis_url = settings.REDIS_URL
        self._redis = None
        self._fallback = InMemoryFallbackCache()
        self._is_connected = False
        self._last_connect_attempt = 0.0

    async def _ensure_connection(self):
        if self._is_connected and self._redis is not None:
            return
        now = time.monotonic()
        if (now - self._last_connect_attempt) < 10.0:
            return
        self._last_connect_attempt = now
        try:
            import redis.asyncio as aioredis
            self._redis = aioredis.from_url(
                self.redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_timeout=1.5,
                socket_connect_timeout=1.5,
            )
            await self._redis.ping()
            self._is_connected = True
            logger.info("Connected to Redis distributed cache at %s", self.redis_url)
        except Exception as e:
            self._is_connected = False
            self._redis = None
            logger.info("Redis not active (%s). Operating in high-performance in-memory fallback mode.", str(e))

    def _require_redis_in_production(self, reason: str) -> None:
        if settings.ENVIRONMENT == "production":
            logger.error("Redis unavailable in production (%s); failing closed without memory fallback.", reason)
            raise RedisUnavailableError()

    async def get(self, key: str) -> Optional[str]:
        await self._ensure_connection()
        if self._is_connected and self._redis:
            try:
                return await self._redis.get(key)
            except Exception as exc:
                self._is_connected = False
                self._require_redis_in_production(f"get failed: {exc}")
        self._require_redis_in_production("not connected on get")
        return self._fallback.get(key)

    async def set(self, key: str, value: str, ex: Optional[int] = None) -> bool:
        await self._ensure_connection()
        if self._is_connected and self._redis:
            try:
                await self._redis.set(key, value, ex=ex)
                return True
            except Exception as exc:
                self._is_connected = False
                self._require_redis_in_production(f"set failed: {exc}")
        self._require_redis_in_production("not connected on set")
        return self._fallback.set(key, value, ex=ex)

    async def delete(self, key: str) -> bool:
        await self._ensure_connection()
        if self._is_connected and self._redis:
            try:
                return bool(await self._redis.delete(key))
            except Exception as exc:
                self._is_connected = False
                self._require_redis_in_production(f"delete failed: {exc}")
        self._require_redis_in_production("not connected on delete")
        return self._fallback.delete(key)

    async def ttl(self, key: str) -> int:
        await self._ensure_connection()
        if self._is_connected and self._redis:
            try:
                return int(await self._redis.ttl(key))
            except Exception as exc:
                self._is_connected = False
                self._require_redis_in_production(f"ttl failed: {exc}")
        self._require_redis_in_production("not connected on ttl")
        return self._fallback.ttl(key)

    async def atomic_reserve_attempt(self, key: str, max_attempts: int, ttl_seconds: int) -> Tuple[bool, int]:
        await self._ensure_connection()
        if self._is_connected and self._redis:
            try:
                res = await self._redis.eval(_RESERVE_ATTEMPT_LUA, 1, key, int(max_attempts), int(ttl_seconds))
                return bool(int(res[0])), int(res[1])
            except Exception as exc:
                self._is_connected = False
                self._require_redis_in_production(f"atomic_reserve_attempt failed: {exc}")
        self._require_redis_in_production("not connected on atomic_reserve_attempt")
        return self._fallback.atomic_reserve_attempt(key, int(max_attempts), int(ttl_seconds))

    async def acquire_otp_send_slot(
        self,
        phone: str,
        cooldown_seconds: int,
        daily_limit: int,
        daily_window_seconds: int = 86400,
    ) -> Tuple[bool, str, int]:
        cooldown_key = f"otp_cd:{phone}"
        daily_key = f"otp_daily:{phone}"
        await self._ensure_connection()
        if self._is_connected and self._redis:
            try:
                res = await self._redis.eval(
                    _ACQUIRE_OTP_SLOT_LUA,
                    2,
                    cooldown_key,
                    daily_key,
                    int(cooldown_seconds),
                    int(daily_limit),
                    int(daily_window_seconds),
                )
                return bool(int(res[0])), str(res[1]), int(res[2])
            except Exception as exc:
                self._is_connected = False
                self._require_redis_in_production(f"acquire_otp_send_slot failed: {exc}")
        self._require_redis_in_production("not connected on acquire_otp_send_slot")
        return self._fallback.acquire_otp_send_slot(
            cooldown_key,
            daily_key,
            int(cooldown_seconds),
            int(daily_limit),
            int(daily_window_seconds),
        )

    async def get_json(self, key: str) -> Optional[Any]:
        import json
        val = await self.get(key)
        if val:
            try:
                return json.loads(val)
            except Exception:
                pass
        return None

    async def set_json(self, key: str, value: Any, expire_seconds: Optional[int] = None) -> bool:
        import json
        val = json.dumps(value, ensure_ascii=False)
        return await self.set(key, val, ex=expire_seconds)

    async def is_connected(self) -> bool:
        await self._ensure_connection()
        return self._is_connected


# Global Singleton
redis_service = ResilientRedisService()
redis_client = redis_service
