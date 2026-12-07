# GraphSpy Nexus

GraphSpy Nexus is a standalone control plane for authorized assessment planning, job tracking, and audit. The Frontserver is a separate React web application that communicates with the Nexus API.

## Current repository layout

- `backend/` — FastAPI API, PostgreSQL persistence, authentication, assessment records, and audit events.
- `frontserver/` — independent React + TypeScript dashboard.
- `deploy/` — Docker Compose stack and environment template.
- `docs/` — architecture, security, deployment, and roadmap.

## Two-VPS topology

- VPS 1: existing GraphSpy installation. This project does not modify it.
- VPS 2: Nexus API, independent Frontserver, PostgreSQL, and a TLS reverse-proxy edge.

## Implemented foundation

- One-time administrator bootstrap
- Administrator, operator, and read-only employee roles
- Administrator-managed employee accounts with enable/disable controls
- Argon2 password hashing
- Opaque server-side sessions with HttpOnly/SameSite cookies
- CSRF validation for state-changing authenticated requests
- Assessment record create/list/update API
- Audit event records
- Independent Frontserver dashboard with classic admin-console styling and branded SVG favicon
- Redis-backed shared polling coordination primitives (leases, cache publication, and token-bucket budgets)
- Docker Compose deployment layout and initial CI workflow

Assessment records are currently organizational records only. They do not launch scans, execute commands, or trigger GraphSpy. The GraphSpy connector remains unimplemented and disabled. Redis polling primitives are present, but no GraphSpy requests are issued yet. See `docs/POLLING_SCALE.md` for the intended high-traffic design.

## Security boundary

The project does not expose GraphSpy's raw device-code endpoints, credential database, reusable token storage/export, browser sessions, cookies, PRTs, MFA responses, or arbitrary command execution. No passwords or MFA responses are collected. Any future integration must be a narrow, reviewed interface with explicit authorization and auditable allow-listed operations.

## Local deployment

1. Copy `deploy/.env.example` to `deploy/.env`.
2. Generate two different long random hexadecimal secrets for `POSTGRES_PASSWORD` and `BOOTSTRAP_TOKEN`.
3. Run from the repository root:

       docker compose --env-file deploy/.env -f deploy/compose.yaml up --build

4. Put the web service behind TLS before exposing it publicly. The backend and database should not be directly internet-accessible.
5. Create the first administrator with `POST /api/auth/bootstrap`, then remove `BOOTSTRAP_TOKEN` from the runtime environment.

See `docs/DEPLOYMENT.md`, `docs/SECURITY.md`, and `docs/ROADMAP.md`.

## Release status

Initial development foundation only. It is not yet production-approved. CI results, migration management, rate limiting, TLS configuration, backup/restore testing, monitoring, and an independent security review are still required. No AWS resources have been changed by these commits.
