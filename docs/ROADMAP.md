# Build roadmap

## Foundation committed

- [x] Separate backend and Frontserver source trees
- [x] PostgreSQL-backed user, session, assessment, and audit models
- [x] One-time administrator bootstrap
- [x] Administrator/operator/viewer roles and admin-managed employee accounts
- [x] Argon2 password hashing and opaque server-side sessions
- [x] CSRF protection for state-changing authenticated requests
- [x] Assessment record API and initial dashboard
- [x] Docker Compose deployment layout
- [x] Light administration-console visual theme
- [x] Branded SVG favicon
- [x] Redis service for shared polling coordination
- [x] Distributed refresh lease, shared snapshot cache, and token-bucket primitives
- [x] Alembic schema migrations and durable allow-listed background-task worker foundation
- [x] Backend health/readiness checks and initial request hardening
- [x] Public Frontserver / private API service topology in Compose

## Before production

- [ ] Validate migrations against a clean database and document safe adoption of any existing schema
- [ ] Run CI after the latest worker and migration changes; resolve failures
- [ ] Add simulated connector load tests and tune polling limits from measurements
- [ ] Implement and review a narrow GraphSpy connector contract before enabling any GraphSpy calls
- [ ] Add reverse-proxy rate limits, trusted-proxy configuration, and security headers
- [ ] Add backup/restore automation and verify recovery
- [ ] Add structured logging, monitoring, and alerting
- [ ] Complete TLS/domain deployment configuration
- [ ] Independent security review and authorization workflow review

## Explicitly out of scope

- Public relay/display of GraphSpy-generated Microsoft device-authentication codes
- Credential, MFA response, reusable token, cookie, or PRT collection/export
- Arbitrary GraphSpy API proxying, shell commands, or unrestricted execution
