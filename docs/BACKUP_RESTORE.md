# PostgreSQL backup and restore validation

These scripts operate only when an operator runs them on the Nexus host. Repository changes do not run backups, restore data, or touch either VPS.

## Create a backup

From the repository root on the deployed Nexus host:

```bash
chmod 700 deploy/backup-postgres.sh deploy/test-restore.sh
./deploy/backup-postgres.sh
```

The script uses `pg_dump --format=custom` through the private Compose database service, writes a collision-resistant UTC-stamped archive using an atomic temporary-file workflow under `deploy/backups/`, sets restrictive file permissions, and creates a SHA-256 checksum. Keep backups outside the VPS as well, encrypted at rest, with access limited to deployment administrators. Do not commit backup archives.

## Test restoration safely

```bash
./deploy/test-restore.sh deploy/backups/nexus-YYYYMMDDTHHMMSS-PID.dump
```

The restore test creates a uniquely named temporary database in the existing PostgreSQL container, restores the archive into that database, checks the Alembic revision and user table, and drops the temporary database on exit. It does not overwrite the live `nexus` database.

A successful test is not a complete disaster-recovery exercise. Before production, also test restoring onto a separate clean PostgreSQL instance, verify application login and representative records, and document recovery time and recovery point objectives. Never test destructive restore commands against the live database.

## Operational requirements

- Run backups on a schedule using a host-level scheduler only after deployment approval.
- Retain multiple daily and weekly generations; define retention to meet business needs.
- Copy encrypted archives to storage outside VPS 2.
- Monitor backup exit status and storage capacity.
- Perform periodic restore tests and record the archive checksum, restore date, and result.
- Keep `deploy/.env` and database credentials out of backups stored alongside application files.
