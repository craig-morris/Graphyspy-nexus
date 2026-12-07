# Nexus gateway architecture

## Purpose

Nexus is the public-facing application and security boundary for the existing GraphSpy engine. GraphSpy remains on VPS 1 and is not modified by this repository. Nexus runs on VPS 2 and is the only component intended to accept public browser traffic.

## Network layout

- Public internet -> HTTPS reverse proxy -> Nexus Frontserver.
- Frontserver -> Nexus API over the private Compose network.
- Nexus API -> GraphSpy only through a future explicitly reviewed, authenticated connector on a private network path.
- PostgreSQL and Redis are private Compose services and must not publish host ports.
- GraphSpy must not expose its management/API ports directly to the public internet.

## Gateway responsibilities

1. Authenticate and authorize browser users before any backend operation.
2. Bind every browser request to a server-side Nexus session.
3. Enforce CSRF protection on state-changing requests, request size limits, per-user and per-session rate limits, and strict timeouts.
4. Validate every connector operation against a fixed allow-list; never accept arbitrary URLs, shell commands, or caller-supplied GraphSpy paths.
5. Keep GraphSpy credentials and connector secrets server-side, outside source control and outside browser responses.
6. Record who requested each operation, when it happened, the operation category, and its outcome without recording authentication secrets.
7. Return normalized, minimal status data to the browser. Do not proxy GraphSpy's raw responses.
8. Fail closed when GraphSpy is unreachable or connector authentication fails; do not bypass the gateway.

## Device authorization boundary

The repository does not implement a public relay or display endpoint for GraphSpy-generated Microsoft device-authentication codes. The UI must not expose authentication secrets, access/refresh tokens, browser cookies, MFA responses, PRTs, or credential-store records. A future integration requires an independently reviewed contract and explicit approval before any GraphSpy connection is enabled.

## Current implementation state

- The API, Frontserver, PostgreSQL, Redis and worker are separate services.
- Backend, database and Redis have no published host ports in Compose.
- The Frontserver proxies browser API traffic to the backend on the private Compose network.
- The GraphSpy connector is disabled and does not make GraphSpy requests.
- No VPS configuration or live deployment is changed by repository commits.
