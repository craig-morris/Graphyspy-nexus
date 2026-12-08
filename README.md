# GraphSpy Nexus

GraphSpy Nexus is a standalone control plane for authorized assessment planning, job tracking, account administration, and audit. The Frontserver is a separate React web application that communicates with the Nexus API.

## Architecture

- **GraphSpy VPS:** runs the existing GraphSpy installation. Nexus does not modify it.
- **Nexus VPS:** runs the independent Frontserver, FastAPI backend, PostgreSQL database, Redis, and background worker.
- **Private connector:** a WireGuard link connects Nexus to a narrowly scoped, read-only GraphSpy health bridge. The bridge reports only whether the local GraphSpy listener is reachable; it is not a general GraphSpy API proxy.

## Implemented capabilities

- Administrator bootstrap and administrator, operator, and read-only viewer roles
- Admin-managed accounts, Argon2 password hashing, opaque server-side sessions, session revocation, and CSRF protection
- Assessment records with status management, audit events, and an administrator-only audit log
- Dashboard metrics and background-task history
- A fixed, read-only GraphSpy health-check task; assessment records do not launch scans
- PostgreSQL-backed background task queue with capacity limits, worker lease fencing, and queue observability
- Redis-backed atomic authentication rate limiting with fail-closed behavior and `noeviction` configuration
- Automated PostgreSQL backups, SHA-256 validation, encrypted S3 off-site copies, daily scheduling, 90-day S3 lifecycle retention, and 7-day local retention
- CI coverage for backend tests, real Redis rate-limit behavior, PostgreSQL migration cycles, backup/restore round trips, and deployment scripts

## Security boundary

Assessment execution remains disabled. Nexus currently supports planning, records, audit, and a fixed read-only health check only. It does not expose arbitrary command execution, a general GraphSpy proxy, authentication-code relay, reusable OAuth token export, cookies, PRTs, or MFA response collection. Any future execution capability requires a separate design, explicit authorization, and security review.

## Deployment and operations

The production deployment uses a separate Nexus VPS, a private WireGuard path to the GraphSpy VPS, and HTTPS at the public edge. The database, Redis, backend, and internal Frontserver listener are not intended to be directly exposed to the internet.

See:
- `docs/DEPLOYMENT.md` — deployment outline
- `docs/SECURITY.md` — security boundaries and controls
- `docs/PRIVATE_GRAPHSPY_NETWORK.md` — private network arrangement
- `docs/PRODUCTION_BACKUP_RUNBOOK.md` — encrypted off-site backup operations
- `docs/ROADMAP.md` — current product-readiness priorities

## Release status

The current deployment is an operational foundation for authorized planning, tracking, administration, audit, and read-only health monitoring. It is **not** an assessment execution platform and has not been represented as independently security-certified. Before a wider release, complete a focused user guide and onboarding review, confirm monitoring/alert ownership, and obtain an independent security and authorization-workflow review.
