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
- Argon2 password hashing and authenticated password changes that revoke other active sessions
- Opaque server-side sessions with HttpOnly/SameSite cookies, per-user session listing, self-revocation, administrator revocation, and revocation on account disable
- CSRF validation for state-changing authenticated requests
- Assessment record create/list/update API
- Persisted audit events with an administrator-only, paginated audit-log screen
- Independent Frontserver dashboard with classic admin-console styling and branded SVG favicon
- Redis-backed shared polling coordination primitives (leases, cache publication, and token-bucket budgets)
- Docker Compose deployment layout, a read-only VPS 2 configuration preflight, and CI workflow

Assessment records are currently organizational records only. They do not launch scans, execute commands, or trigger GraphSpy. A fixed-path, read-only GraphSpy health connector skeleton is present but remains disabled because the existing GraphSpy endpoint/header contract has not been verified. Redis polling primitives are present; no authentication-code relay or general GraphSpy proxy is provided. See `docs/POLLING_SCALE.md` for the intended high-traffic design.

## Security boundary

The project does not expose GraphSpy's raw device-code endpoints, credential database, reusable token storage/export, browser sessions, cookies, PRTs, MFA responses, or arbitrary command execution. No passwords or MFA responses are collected. Any future integration must be a narrow, reviewed interface with explicit authorization and auditable allow-listed operations.

## Local deployment

1. Copy `deploy/.env.example` to `deploy/.env`.
2. Generate two different long random hexadecimal secrets for `POSTGRES_PASSWORD` and `BOOTSTRAP_TOKEN`.
3. Run from the repository root:

       docker compose --env-file deploy/.env -f deploy/compose.yaml up --build

4. Put the web service behind TLS before exposing it publicly. The backend and database should not be directly internet-accessible.
5. Create the first administrator with `POST /api/auth/bootstrap`, then remove `BOOTSTRAP_TOKEN` from the runtime environment.

See `docs/DEPLOYMENT.md`, `docs/SECURITY.md`, `docs/BACKUP_RESTORE.md`, `docs/PRIVATE_GRAPHSPY_NETWORK.md`, and `docs/ROADMAP.md`.

## Release status

Development foundation with passing automated backend tests, deployment-script syntax checks, and frontend production build (CI run #113). It is not yet production-approved: deployment-specific WireGuard and firewall verification, a real backup/restore exercise on a disposable database, monitoring, and an independent security review remain outstanding. No deployment or VPS changes have been made.
