import asyncio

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
