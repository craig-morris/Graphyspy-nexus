"""Shared Redis primitives for bounded connector polling.

No GraphSpy HTTP calls are made here. A reviewed adapter may use these primitives
so many Nexus clients share one cached refresh and a centrally bounded poll rate.
"""
import json
import secrets
from dataclasses import dataclass
from typing import Any

from redis.asyncio import Redis

_RELEASE_IF_OWNER = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
  redis.call('SET', KEYS[2], ARGV[2], 'EX', ARGV[3])
  redis.call('DEL', KEYS[1])
  return 1
end
return 0
"""

_TOKEN_BUCKET = """
local now = redis.call('TIME')
local current = tonumber(now[1]) + tonumber(now[2]) / 1000000
local state = redis.call('HMGET', KEYS[1], 'tokens', 'updated')
local tokens = tonumber(state[1]) or tonumber(ARGV[1])
local updated = tonumber(state[2]) or current
local capacity = tonumber(ARGV[1])
local refill = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
tokens = math.min(capacity, tokens + math.max(0, current - updated) * refill)
local allowed = 0
if tokens >= cost then tokens = tokens - cost; allowed = 1 end
redis.call('HSET', KEYS[1], 'tokens', tokens, 'updated', current)
redis.call('EXPIRE', KEYS[1], math.max(2, math.ceil(capacity / refill) * 2))
return allowed
"""

@dataclass(frozen=True)
class PollPolicy:
    cache_ttl_seconds: int = 8
    refresh_lease_seconds: int = 10
    bucket_capacity: int = 3
    refill_per_second: float = 0.2

    def __post_init__(self) -> None:
        if self.cache_ttl_seconds < 1 or self.refresh_lease_seconds < 2:
            raise ValueError("Cache TTL and lease duration are too small")
        if self.bucket_capacity < 1 or self.refill_per_second <= 0:
            raise ValueError("Polling budget must be positive")

class PollCoordinator:
    def __init__(self, redis: Redis, namespace: str = "nexus:poll", policy: PollPolicy | None = None):
        self.redis = redis
        self.namespace = namespace
        self.policy = policy or PollPolicy()

    def _key(self, instance: str, suffix: str) -> str:
        if not instance or len(instance) > 120 or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-" for ch in instance):
            raise ValueError("Invalid connector instance key")
        return f"{self.namespace}:{instance}:{suffix}"

    async def get_snapshot(self, instance: str) -> dict[str, Any] | None:
        raw = await self.redis.get(self._key(instance, "snapshot"))
        return json.loads(raw) if raw else None

    async def acquire_refresh(self, instance: str) -> str | None:
        lease = secrets.token_urlsafe(24)
        ok = await self.redis.set(self._key(instance, "lease"), lease, ex=self.policy.refresh_lease_seconds, nx=True)
        return lease if ok else None

    async def poll_budget_available(self, instance: str) -> bool:
        result = await self.redis.eval(
            _TOKEN_BUCKET, 1, self._key(instance, "budget"),
            self.policy.bucket_capacity, self.policy.refill_per_second, 1,
        )
        return bool(result)

    async def publish_and_release(self, instance: str, lease: str, snapshot: dict[str, Any]) -> bool:
        safe = json.dumps(snapshot, separators=(",", ":"), ensure_ascii=True)
        result = await self.redis.eval(
            _RELEASE_IF_OWNER, 2, self._key(instance, "lease"), self._key(instance, "snapshot"),
            lease, safe, self.policy.cache_ttl_seconds,
        )
        return bool(result)

    async def release_refresh(self, instance: str, lease: str) -> bool:
        script = "if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('DEL', KEYS[1]) else return 0 end"
        return bool(await self.redis.eval(script, 1, self._key(instance, "lease"), lease))
