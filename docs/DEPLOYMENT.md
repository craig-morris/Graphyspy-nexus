# Deployment outline

1. Provision VPS 2 with Ubuntu 24.04, Docker Engine, and the Compose plugin. Keep VPS 1 unchanged.
2. Point a dedicated hostname at VPS 2 and configure TLS termination before public use.
3. Copy deploy/.env.example to deploy/.env and generate two separate long random secrets for POSTGRES_PASSWORD and BOOTSTRAP_TOKEN. Restrict the file to the deployment administrator.
4. Start the stack from the repository root with: docker compose --env-file deploy/.env -f deploy/compose.yaml up --build -d
5. The application is initially reachable on the configured HTTP_PORT. Do not expose this plain HTTP port publicly; place a TLS reverse proxy or load balancer in front of it.
6. Create the first administrator using POST /api/auth/bootstrap with username, a password of at least 14 characters, and bootstrap_token. The response returns the CSRF token. Store it only in the browser session; do not log it.
7. Remove BOOTSTRAP_TOKEN from the runtime environment and restart the backend after successful setup. Bootstrap also permanently closes after the first user exists.
8. Verify /health, sign in, create a test assessment record, and confirm audit events. Test database backups and restoration before operational use.

No deployment to AWS is performed by repository changes. Production rollout requires explicit approval and environment-specific review.
