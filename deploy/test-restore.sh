#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
ENV_FILE="${ENV_FILE:-deploy/.env}"
BACKUP="${1:-}"
if [[ ! -f "$ENV_FILE" ]]; then echo "Missing $ENV_FILE." >&2; exit 1; fi
if [[ -z "$BACKUP" || ! -s "$BACKUP" ]]; then echo "Usage: $0 deploy/backups/nexus-YYYYMMDDTHHMMSSZ.dump" >&2; exit 2; fi
if [[ ! -s "$BACKUP.sha256" ]]; then echo "Missing backup checksum: $BACKUP.sha256" >&2; exit 1; fi
(cd "$(dirname "$BACKUP")" && sha256sum -c "$(basename "$BACKUP").sha256")
docker compose --env-file "$ENV_FILE" -f deploy/compose.yaml exec -T db pg_restore --list < "$BACKUP" >/dev/null
STAMP="$(date -u +%Y%m%d%H%M%S)"
TEST_DB="nexus_restore_test_${STAMP}_$$"
cleanup() {
  docker compose --env-file "$ENV_FILE" -f deploy/compose.yaml exec -T db psql -U nexus -d postgres -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS \"$TEST_DB\"" >/dev/null || true
}
trap cleanup EXIT
docker compose --env-file "$ENV_FILE" -f deploy/compose.yaml exec -T db psql -U nexus -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE \"$TEST_DB\""
docker compose --env-file "$ENV_FILE" -f deploy/compose.yaml exec -T db pg_restore -U nexus -d "$TEST_DB" --no-owner --no-privileges --exit-on-error < "$BACKUP"
VERSION="$(docker compose --env-file "$ENV_FILE" -f deploy/compose.yaml exec -T db psql -U nexus -d "$TEST_DB" -Atc 'SELECT version_num FROM alembic_version LIMIT 1')"
USERS="$(docker compose --env-file "$ENV_FILE" -f deploy/compose.yaml exec -T db psql -U nexus -d "$TEST_DB" -Atc 'SELECT COUNT(*) FROM users')"
if [[ -z "$VERSION" ]]; then echo "Restore check failed: Alembic version missing." >&2; exit 1; fi
echo "Restore test passed. Alembic revision: $VERSION; restored users: $USERS."
