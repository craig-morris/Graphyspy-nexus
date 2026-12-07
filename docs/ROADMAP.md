# Build roadmap

## Foundation committed

- [x] Separate backend and Frontserver source trees
- [x] PostgreSQL-backed user, session, assessment, and audit models
- [x] One-time administrator bootstrap
- [x] Argon2 password hashing and opaque server-side sessions
- [x] CSRF protection for state-changing authenticated requests
- [x] Assessment record API and initial dashboard
- [x] Docker Compose deployment layout
- [x] Classic administration-console visual theme
- [x] Branded SVG favicon
- [x] Redis service for shared polling coordination
- [x] Distributed refresh lease, shared snapshot cache, and token-bucket primitives

## Before production

- [ ] Run CI and resolve all failures
- [ ] Add simulated connector load tests and tune polling limits from measurements
- [ ] Implement a separately reviewed, read-only GraphSpy adapter (disabled until approved)
- [ ] Add database migrations and migration rollback procedure
- [ ] Add reverse-proxy rate limits and security headers
- [ ] Add backup/restore automation and verify recovery
- [ ] Add structured logging, monitoring, and alerting
- [ ] Complete TLS/domain deployment configuration
- [ ] Independent security review and authorization workflow review

## Later, subject to explicit approval

- [ ] Design a narrow GraphSpy adapter after reviewing the exact safe interface
- [ ] Keep connector disabled by default; no raw credential/device-code handling, token export, session/cookie/PRT collection, MFA capture, or arbitrary command execution
