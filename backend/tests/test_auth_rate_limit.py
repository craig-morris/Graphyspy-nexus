import asyncio
import os

import pytest
from redis.asyncio import Redis

from app.hardening import AUTH_RATE_LIMIT_SCRIPT, increment_auth_counter


class FakeRedis:
    def __init__(self, count=0, ttl=-1):
        self.count = count
        self.ttl = ttl
        self.calls = 0

    async def eval(self, script, number_of_keys, key, window_seconds):
        assert number_of_keys == 1
        assert key == "nexus:auth-rate:test"
        assert "INCR" in script
        assert "EXPIRE" in script
        assert "TTL" in script
        self.calls += 1
        self.count += 1
        if self.ttl < 0:
            self.ttl = int(window_seconds)
        return [self.count, self.ttl]


def test_auth_counter_sets_expiry_atomically_on_first_increment():
    redis = FakeRedis()

    count, ttl = asyncio.run(increment_auth_counter(
        redis, "nexus:auth-rate:test", 60
    ))

    assert count == 1
    assert ttl == 60
    assert redis.calls == 1
    assert "if ttl < 0 then" in AUTH_RATE_LIMIT_SCRIPT


def test_auth_counter_preserves_existing_window_expiry():
    redis = FakeRedis(count=1, ttl=37)

    count, ttl = asyncio.run(increment_auth_counter(
        redis, "nexus:auth-rate:test", 60
    ))

    assert count == 2
    assert ttl == 37


def test_auth_counter_repairs_legacy_key_without_expiry():
    redis = FakeRedis(count=4, ttl=-1)

    count, ttl = asyncio.run(increment_auth_counter(
        redis, "nexus:auth-rate:test", 60
    ))

    assert count == 5
    assert ttl == 60


def test_auth_counter_runs_atomically_on_real_redis():
    redis_url = os.getenv("REDIS_URL")
    if not redis_url:
        pytest.skip("Real Redis integration test requires REDIS_URL")

    async def exercise():
        client = Redis.from_url(redis_url, decode_responses=True)
        key = "nexus:ci:auth-rate-counter-test"
        await client.delete(key)
        try:
            first_count, first_ttl = await increment_auth_counter(client, key, 60)
            assert first_count == 1
            assert 1 <= first_ttl <= 60

            second_count, second_ttl = await increment_auth_counter(client, key, 60)
            assert second_count == 2
            assert 1 <= second_ttl <= first_ttl

            # Simulate a legacy counter that lost its expiry; the Lua script
            # must restore the fixed window instead of leaving a permanent key.
            await client.set(key, "7")
            repaired_count, repaired_ttl = await increment_auth_counter(client, key, 60)
            assert repaired_count == 8
            assert 1 <= repaired_ttl <= 60
        finally:
            await client.delete(key)
            await client.aclose()

    asyncio.run(exercise())
