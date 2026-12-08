#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
ENV_FILE="${ENV_FILE:-deploy/.env}"
BACKUP_DIR="${BACKUP_DIR:-deploy/backups}"
if [[ ! -f "$ENV_FILE" ]]; then echo "Missing $ENV_FILE; copy deploy/.env.example and configure it first." >&2; exit 1; fi
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

# Serialize backups so concurrent scheduler/manual runs cannot overlap.
LOCK_FILE="$BACKUP_DIR/.backup.lock"
exec 9>"$LOCK_FILE"
chmod 600 "$LOCK_FILE"
if ! flock -n 9; then
  echo "Another PostgreSQL backup is already running; refusing to overlap." >&2
  exit 1
fi

STAMP="$(date -u +%Y%m%dT%H%M%S)-$$"
OUT="$BACKUP_DIR/nexus-$STAMP.dump"
CHECKSUM="$OUT.sha256"
TMP="$(mktemp "$BACKUP_DIR/.nexus-$STAMP.XXXXXX.tmp")"
CHECKSUM_TMP="$(mktemp "$BACKUP_DIR/.nexus-$STAMP.XXXXXX.sha256.tmp")"
cleanup() { rm -f "$TMP" "$CHECKSUM_TMP"; }
trap cleanup EXIT

docker compose --env-file "$ENV_FILE" -f deploy/compose.yaml exec -T db pg_dump -U nexus -d nexus --format=custom > "$TMP"
if [[ ! -s "$TMP" ]]; then echo "Backup failed: pg_dump produced an empty archive." >&2; exit 1; fi

# Validate the custom-format archive before making it visible as a completed backup.
docker compose --env-file "$ENV_FILE" -f deploy/compose.yaml exec -T db pg_restore --list < "$TMP" >/dev/null
chmod 600 "$TMP"
HASH="$(sha256sum "$TMP" | awk '{print $1}')"
printf '%s  %s\n' "$HASH" "$(basename "$OUT")" > "$CHECKSUM_TMP"
chmod 600 "$CHECKSUM_TMP"

# Publish only after dump validation and checksum generation have succeeded.
mv -- "$TMP" "$OUT"
mv -- "$CHECKSUM_TMP" "$CHECKSUM"
trap - EXIT
echo "Backup created: $OUT"
echo "Checksum: $CHECKSUM"
