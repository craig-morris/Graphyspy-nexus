# Security notes

- Passwords are hashed with Argon2id through argon2-cffi.
- Login performs a dummy Argon2 verification for unknown and disabled usernames to reduce username-enumeration timing differences; login failures use the same response.
- Login and bootstrap attempts use an atomic Redis counter with a fixed expiry window.
- Redis uses a bounded memory allocation and the `noeviction` policy so memory pressure cannot silently evict active authentication counters. If Redis cannot accept a counter write, authentication rate limiting fails closed with HTTP 503 rather than bypassing the limit; monitor Redis memory and availability.
- Sessions use random opaque values; only SHA-256 digests are stored server-side.
- Session cookies are HttpOnly, SameSite=Strict, and Secure by default.
- State-changing authenticated API requests require the session CSRF token.
- Initial administrator creation is one-time and requires a deployment secret. Remove BOOTSTRAP_TOKEN after setup.
- Role checks separate administrators, operators, and read-only viewers; employee account creation and disable controls are administrator-only.
- Disabled accounts are rejected at login and on every authenticated request; disabling an account revokes all of its active sessions.
- Users can inspect and revoke their own sessions; administrators can revoke all sessions for an employee. Session tokens are never returned by the session-management API.
- Users can change their password after verifying the current password; this revokes their other active sessions and rotates the current CSRF token.
- Audit events are administrator-only and returned with bounded pagination.
- Do not expose the backend port publicly. Put the Frontserver behind TLS before enabling Secure cookies.
- Configure strong independent database and bootstrap secrets outside source control.
- Keep reverse-proxy rate limiting enabled as an additional outer layer. Backup/restore validation on a disposable database, dependency scanning, migration management, and an independent security review remain separate hardening tasks.

No password, MFA response, reusable access/refresh token, cookie, or PRT is requested or stored by this application.
