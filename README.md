# GraphSpy Nexus

GraphSpy Nexus is a standalone authorization, assessment orchestration, and audit application. The Frontserver is a separate web client and communicates with Nexus only through its HTTP API.

## Deployment topology

- VPS 1: existing GraphSpy installation. This project does not modify it.
- VPS 2: Nexus API, independent Frontserver, PostgreSQL, and reverse proxy.

## Security boundary

The initial release deliberately does not integrate with GraphSpy's raw device-code endpoints, credential database, token storage, browser sessions, cookies, PRTs, MFA responses, or arbitrary command execution. No reusable credentials are collected or relayed. External integrations remain disabled until a narrowly scoped, reviewed interface is designed and explicitly enabled.

## Components

- `backend/`: FastAPI service, SQLAlchemy models, authentication, assessment/job APIs, and audit events.
- `frontserver/`: independent React + TypeScript application.
- `deploy/`: Docker Compose and reverse proxy configuration.
- `docs/`: architecture and deployment notes.

## Local development

Copy `deploy/.env.example` to `deploy/.env`, set strong unique secrets, then run `docker compose --env-file deploy/.env -f deploy/compose.yaml up --build`.

The first administrator is created using the one-time bootstrap endpoint when `BOOTSTRAP_TOKEN` is configured. See `docs/DEPLOYMENT.md`.

## Status

Initial foundation. Production deployment must wait for environment-specific secrets, domain/TLS configuration, automated tests, and a security review.
