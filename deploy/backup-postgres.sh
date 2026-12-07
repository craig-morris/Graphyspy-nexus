#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
ENV_FILE="${ENV_FILE:-deploy/.env}"
BACKUP_DIR="${BACKUP_DIR:-deploy/backups}"
if [[ ! -f "$ENV_FILE" ]]; then echo "Missing $ENV_FILE; copy deploy/.env.example and configure it first." >&2; exit 1; fi
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%S)-$$"
OUT="$BACKUP_DIR/nexus-$STAMP.dump"
TMP="$(mktemp "$BACKUP_DIR/.nexus-$STAMP.XXXXXX.tmp")"
cleanup() { rm -f "$TMP" "$OUT" "$OUT.sha256"; }
trap cleanup EXIT
docker compose --env-file "$ENV_FILE" -f deploy/compose.yaml exec -T db pg_dump -U nexus -d nexus --format=custom > "$TMP"
test -s "$TMP"
chmod 600 "$TMP"
mv -- "$TMP" "$OUT"
(cd "$BACKUP_DIR" && sha256sum "$(basename "$OUT")" > "$(basename "$OUT").sha256")
chmod 600 "$OUT" "$OUT.sha256"
trap - EXIT
echo "Backup created: $OUT"
echo "Checksum: $OUT.sha256"
