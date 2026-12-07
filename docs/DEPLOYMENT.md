# Deployment outline

1. Provision VPS 2 with Ubuntu 24.04, Docker Engine, and the Compose plugin. Keep VPS 1 unchanged.
2. Point a dedicated hostname at VPS 2 and configure the host-level Nginx TLS virtual host using `deploy/nginx-site.conf.example`. Replace the example hostname and certificate paths.
3. Copy `deploy/.env.example` to `deploy/.env`, set the final HTTPS hostname in `FRONTEND_ORIGIN`, and generate two different 64-character hexadecimal secrets for `POSTGRES_PASSWORD` and `BOOTSTRAP_TOKEN` (for each, use `openssl rand -hex 32`). Set the file mode to `600` (`chmod 600 deploy/.env`) and keep it out of Git.
4. Run the read-only deployment preflight from the repository root: `bash deploy/preflight-vps2.sh`. It verifies secret quality, HTTPS settings, connector-disabled state, Docker availability, Compose validity, and loopback-only port publishing. It does not start or modify services.
5. Start the stack from the repository root with: `docker compose --env-file deploy/.env -f deploy/compose.yaml up --build -d`.
6. The Compose frontserver is bound to `127.0.0.1` only. Do not change it to a public bind address. Public traffic must enter through the host Nginx TLS virtual host. The backend, PostgreSQL, and Redis have no published host ports.
7. The host Nginx proxy must overwrite `X-Forwarded-For` and `X-Real-IP` using the actual client address, as shown in the example. Do not accept client-supplied forwarding headers. The internal frontserver preserves the trusted single-address header for the API rate limiter.
8. Create the first administrator using `POST /api/auth/bootstrap` with username, a password of at least 14 characters, and `bootstrap_token`. The response returns the CSRF token. Store it only in the browser session; do not log it.
9. Remove `BOOTSTRAP_TOKEN` from the runtime environment and restart the backend after successful setup. Bootstrap also permanently closes after the first user exists.
10. Verify the public HTTPS site, sign in, create a test assessment record, and confirm audit events and session revocation.
11. Configure and verify the private WireGuard route using `docs/PRIVATE_GRAPHSPY_NETWORK.md`. The included script checks the route and TCP reachability but does not verify GraphSpy's HTTP/API contract.
12. Create a PostgreSQL backup and run the isolated restore test using `docs/BACKUP_RESTORE.md` before operational use.
13. Keep GraphSpy's listener private on VPS 1. Do not enable the Nexus connector until a reviewed, read-only GraphSpy health interface is actually implemented and the private VPS-to-VPS route is verified.

No deployment to AWS is performed by repository changes. Production rollout requires explicit approval and environment-specific review.
