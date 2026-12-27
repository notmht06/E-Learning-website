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

logger = logging.getLogger("platform.redis")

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

    async def get(self, key: str) -> Optional[str]:
        await self._ensure_connection()
        if self._is_connected and self._redis:
            try:
                return await self._redis.get(key)
            except Exception:
                self._is_connected = False
        return self._fallback.get(key)

    async def set(self, key: str, value: str, ex: Optional[int] = None) -> bool:
        await self._ensure_connection()
        if self._is_connected and self._redis:
            try:
                await self._redis.set(key, value, ex=ex)
                return True
            except Exception:
                self._is_connected = False
        return self._fallback.set(key, value, ex=ex)

    async def delete(self, key: str) -> bool:
        await self._ensure_connection()
        if self._is_connected and self._redis:
            try:
                return bool(await self._redis.delete(key))
            except Exception:
                self._is_connected = False
        return self._fallback.delete(key)

    async def ttl(self, key: str) -> int:
        await self._ensure_connection()
        if self._is_connected and self._redis:
            try:
                return int(await self._redis.ttl(key))
            except Exception:
                self._is_connected = False
        return self._fallback.ttl(key)

    async def atomic_reserve_attempt(self, key: str, max_attempts: int, ttl_seconds: int) -> Tuple[bool, int]:
        await self._ensure_connection()
        if self._is_connected and self._redis:
            try:
                res = await self._redis.eval(_RESERVE_ATTEMPT_LUA, 1, key, int(max_attempts), int(ttl_seconds))
                return bool(int(res[0])), int(res[1])
            except Exception:
                self._is_connected = False
        return self._fallback.atomic_reserve_attempt(key, int(max_attempts), int(ttl_seconds))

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
