"""Production request hardening shared by Nexus API instances."""
import hashlib
import ipaddress
import os
import re
import secrets
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from redis.asyncio import Redis
from redis.exceptions import RedisError

REDIS_URL = os.getenv("REDIS_URL", "")
AUTH_LIMIT = max(3, int(os.getenv("AUTH_RATE_LIMIT", "10")))
AUTH_WINDOW = max(30, int(os.getenv("AUTH_RATE_WINDOW_SECONDS", "60")))


AUTH_RATE_LIMIT_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
local ttl = redis.call('TTL', KEYS[1])
if ttl < 0 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
    ttl = tonumber(ARGV[1])
end
return {count, ttl}
"""


async def increment_auth_counter(redis, key: str, window_seconds: int) -> tuple[int, int]:
    """Atomically increment an auth counter and guarantee it has an expiry."""
    count, ttl = await redis.eval(
        AUTH_RATE_LIMIT_SCRIPT, 1, key, window_seconds
    )
    return int(count), max(1, int(ttl))


def client_address(request) -> str:
    """Read the forwarded client IP from the private frontserver proxy chain.

    The public host proxy must overwrite X-Forwarded-For with $remote_addr.
    Compose binds frontserver to loopback and the backend has no published port,
    so this header is supplied only by the trusted reverse-proxy path.
    """
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        candidate = forwarded.split(",", 1)[0].strip()
        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            pass
    peer = request.client.host if request.client else "unknown"
    try:
        return str(ipaddress.ip_address(peer))
    except ValueError:
        return "unknown"


class RequestHardeningMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.redis = Redis.from_url(REDIS_URL, socket_connect_timeout=1, socket_timeout=1, decode_responses=True) if REDIS_URL else None

    async def dispatch(self, request, call_next):
        request_id = request.headers.get("X-Request-ID", "")
        if not re.fullmatch(r"[A-Za-z0-9._-]{8,80}", request_id):
            request_id = secrets.token_hex(16)
        if request.url.path in {"/api/auth/login", "/api/auth/bootstrap"} and self.redis:
            remote = client_address(request)
            identity = hashlib.sha256(remote.encode("utf-8")).hexdigest()[:24]
            key = f"nexus:auth-rate:{identity}"
            try:
                count, ttl = await increment_auth_counter(
                    self.redis, key, AUTH_WINDOW
                )
                if count > AUTH_LIMIT:
                    response = JSONResponse({"detail": "Too many authentication attempts. Try again later."}, status_code=429)
                    response.headers["Retry-After"] = str(ttl)
                    response.headers["X-Request-ID"] = request_id
                    self._headers(response)
                    return response
            except RedisError:
                response = JSONResponse({"detail": "Authentication service temporarily unavailable."}, status_code=503)
                response.headers["Retry-After"] = "5"
                response.headers["X-Request-ID"] = request_id
                self._headers(response)
                return response
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        self._headers(response)
        return response

    @staticmethod
    def _headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault("Cache-Control", "no-store")

    async def close(self):
        if self.redis:
            await self.redis.aclose()
