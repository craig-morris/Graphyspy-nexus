# Product roadmap

## Delivered foundation

- [x] Separate GraphSpy and Nexus applications with independent VPS roles
- [x] PostgreSQL-backed user, session, assessment, and audit models
- [x] One-time administrator bootstrap and administrator/operator/viewer roles
- [x] Admin-managed employee accounts, Argon2 password hashing, and opaque server-side sessions
- [x] CSRF protection, session listing/revocation, and account-disable session revocation
- [x] Assessment record API and dashboard with status management
- [x] Audit log and background-task history
- [x] Fixed, read-only GraphSpy health bridge over private WireGuard; no general proxy or scan execution
- [x] Docker Compose deployment with private internal service bindings and HTTPS reverse-proxy edge
- [x] PostgreSQL migrations validated in CI against PostgreSQL
- [x] Queue capacity controls, worker lease fencing, and admin queue observability
- [x] Atomic Redis authentication rate limiting and Redis `noeviction` policy
- [x] PostgreSQL backup creation and restore round-trip validated in CI
- [x] Encrypted S3 off-site PostgreSQL backups, daily systemd timer, 90-day S3 lifecycle retention, and 7-day local retention deployed

## Next product-readiness work

Keep this list deliberately small. Prioritize clarity and adoption over adding more infrastructure.

- [ ] Write a concise administrator and operator user guide using the deployed UI
- [ ] Review first-login and account-invitation/onboarding steps for clarity
- [ ] Confirm who receives operational alerts and who responds when a service or backup fails
- [ ] Complete an independent security and authorization-workflow review before any broader release

## Deferred

- Load and concurrency testing based on real expected usage
- Production recovery drill against an isolated restore target
- Additional metrics and alerting if operational needs justify them

## Explicitly out of scope

- Public relay or display of GraphSpy-generated Microsoft device-authentication codes
- Collection or export of passwords, MFA responses, reusable access/refresh tokens, cookies, or PRTs
- Arbitrary GraphSpy API proxying, shell commands, or unrestricted execution
- Automatic assessment execution; this remains disabled unless separately designed, authorized, and reviewed
