# Production hardening baseline

This milestone adds a first production-hardening layer; it does not mean the service is deployment-ready.

## Health checks

- `GET /health/live` reports that the API process is responding.
- `GET /health/ready` verifies PostgreSQL and, when `REDIS_URL` is configured, Redis. It returns a generic 503 when a dependency is unavailable.
- `GET /health` remains as a backwards-compatible liveness endpoint.

## Authentication protection

When Redis is configured, login and bootstrap attempts share a Redis-backed per-client-address counter across API workers. Defaults are 10 attempts per 60 seconds and can be changed with `AUTH_RATE_LIMIT` and `AUTH_RATE_WINDOW_SECONDS`. If Redis is unavailable, these authentication endpoints fail closed with 503 rather than silently disabling the control.

The client address currently comes from the ASGI connection peer. Before placing the API behind a reverse proxy, configure trusted-proxy behavior deliberately; do not trust arbitrary client-supplied forwarding headers for rate-limit identity.

## Request protections

Responses include a generated or validated `X-Request-ID`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and `Cache-Control: no-store`.

## Remaining before production

- Add trusted-proxy configuration and edge-level rate limits; confirm client IP handling in the final Nginx topology.
- Add structured logs, metrics, alerting, backup/restore drills, and a bounded background worker lifecycle.
- Run concurrency/load tests with a real Redis and PostgreSQL stack, including dependency outages and burst traffic.
- Validate Alembic migrations and rollback procedure on disposable clean and upgrade databases.
- Keep GraphSpy integration disabled until a narrow connector contract is reviewed and explicitly approved.
