# Production hardening baseline

This milestone adds a production-hardening layer; it is not a substitute for operational recovery drills or an independent security review.

## Health checks

- `GET /health/live` reports that the API process is responding.
- `GET /health/ready` verifies PostgreSQL and, when `REDIS_URL` is configured, Redis. It returns a generic 503 when a dependency is unavailable.
- `GET /health` remains as a backwards-compatible liveness endpoint.

## Authentication protection

When Redis is configured, login and bootstrap attempts share an atomic Redis-backed per-client-address counter across API workers. Defaults are 10 attempts per 60 seconds and can be changed with `AUTH_RATE_LIMIT` and `AUTH_RATE_WINDOW_SECONDS`. If Redis is unavailable, these authentication endpoints fail closed with 503 rather than silently disabling the control. Redis is configured with a bounded memory allocation and `noeviction` so active authentication counters are not silently evicted.

The client address currently comes from the ASGI connection peer. Before placing the API behind a reverse proxy, configure trusted-proxy behavior deliberately; do not trust arbitrary client-supplied forwarding headers for rate-limit identity.

## Request protections

Responses include a generated or validated `X-Request-ID`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and `Cache-Control: no-store`.

## CI-validated controls

- Backend tests exercise authentication rate limiting against a real Redis service.
- CI validates clean PostgreSQL migration upgrade, downgrade, and re-upgrade.
- CI performs a PostgreSQL custom-format backup and restores it into a separate disposable database, then verifies restored data.
- Deployment backup and restore scripts are syntax-checked in CI. The restore script validates the checksum and restores only into a uniquely named temporary database.

## Remaining operational hardening

- Add trusted-proxy configuration and edge-level rate limits; confirm client IP handling in the final Nginx topology.
- Add structured logs, metrics, alerting, and a bounded background worker lifecycle.
- Run concurrency/load tests with a real Redis and PostgreSQL stack, including dependency outages and burst traffic.
- Configure production backup scheduling, encryption, off-host storage, retention, access controls, and monitoring. Perform and record a production recovery drill using an isolated restore target; CI round-trip validation is not a substitute.
- Rehearse the production migration rollback procedure on a disposable copy of the production schema.
- Keep assessment execution disabled. The current GraphSpy integration is limited to the separately hosted, read-only health bridge; do not expand its contract or enable execution without explicit review and approval.
