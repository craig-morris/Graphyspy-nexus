# Architecture

GraphSpy Nexus is the control plane; Frontserver is a separately built and deployed web client. Both run on VPS 2. The existing GraphSpy installation remains on VPS 1 and is not changed by this repository.

The Frontserver talks to Nexus over HTTP. Nexus owns users, sessions, assessment records, and audit events in its own PostgreSQL database. No GraphSpy database is shared.

The first release is intentionally a record-management and authorization foundation. Assessment records do not launch scans or remote commands. Any future connector must use a reviewed, narrow API with explicit authorization, allow-listed operations, scoped credentials, and auditable results. It must not expose device-code credential capture, token export, browser sessions, cookies, PRTs, MFA responses, or arbitrary command execution.
