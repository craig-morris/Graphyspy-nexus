# Polling and high-traffic connector design

## Non-negotiable traffic rule

Browsers and Frontserver instances must never poll GraphSpy directly. They call Nexus. Nexus serves a shared cached snapshot and coordinates a single refresh worker per GraphSpy instance. This prevents a large number of dashboard viewers from multiplying requests against GraphSpy.

## Request path

1. Frontserver requests a Nexus status snapshot. Requests are authenticated and served from Nexus/Redis.
2. If the snapshot is fresh, Nexus returns it immediately without contacting GraphSpy.
3. If stale, Nexus returns the last known snapshot with its age and marks a refresh as due. Only one backend worker can acquire the distributed Redis refresh lease.
4. The future GraphSpy adapter must also acquire a shared token-bucket budget before making a read-only request. It must use bounded connect/read timeouts, a small allow-listed endpoint set, capped response sizes, and exponential backoff with jitter on 429/5xx/timeouts.
5. The worker publishes a normalized, non-sensitive status snapshot to Redis and releases its lease. All Frontserver clients read the same snapshot.
6. If GraphSpy is unavailable or the refresh budget is exhausted, Nexus serves stale data with an explicit stale/degraded indicator rather than holding browser requests open.

## Scaling controls

- Redis provides cross-process leases, a shared cache, and a token-bucket rate budget. These controls work across multiple FastAPI workers; in-process locks alone are insufficient.
- Polling cadence is configured centrally per connector/instance, not by each browser tab.
- Add jitter to scheduled refreshes to avoid synchronized bursts.
- Apply per-tenant and global concurrency caps. Never create an unbounded task or request queue.
- Use circuit breaking after repeated failures; probe again gradually rather than retrying continuously.
- Bound every HTTP call with a timeout and every queue with a maximum depth/age.
- Track poll count, cache hit ratio, refresh duration, 429/5xx rates, queue depth, lease contention, stale-snapshot age, and connector health.
- Browser refreshes should be at least several seconds apart and can use server-sent events later; they must not dictate GraphSpy polling frequency.

## Safety and integration boundary

This repository does not yet contain a GraphSpy adapter and does not issue GraphSpy requests. The coordination primitives are infrastructure only. The eventual adapter must be reviewed and limited to approved read-only health/status and assessment metadata. It must not expose device-code workflows, raw credentials, access/refresh tokens, browser sessions, cookies, PRTs, MFA responses, or arbitrary commands. Connector enablement requires a separately reviewed configuration and explicit operator approval.

## Load testing before enabling the connector

Test with simulated GraphSpy responses before connecting the live system. Include many concurrent Frontserver clients, slow responses, timeouts, 429, 5xx, Redis restart, backend restart, and stale-cache scenarios. Verify that dashboard request volume does not increase GraphSpy poll frequency, that refresh concurrency remains one per instance, and that Nexus returns bounded-time degraded responses. Establish real thresholds from measurements rather than assuming a throughput number.
