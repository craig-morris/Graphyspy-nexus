#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_ROOT="$(mktemp -d)"
trap 'rm -rf "$TMP_ROOT"' EXIT
mkdir -p "$TMP_ROOT/bin" "$TMP_ROOT/backups"
touch "$TMP_ROOT/test.env"
cat > "$TMP_ROOT/bin/docker" <<'DOCKER'
#!/usr/bin/env bash
set -Eeuo pipefail
case "$*" in
  *" pg_dump "*)
    if [[ "${FAKE_DOCKER_MODE:-valid}" == "empty" ]]; then exit 0; fi
    printf 'PGDMP-test-archive\n'
    ;;
  *"pg_restore --list"*)
    data="$(cat)"
    [[ "${FAKE_DOCKER_MODE:-valid}" == "valid" && "$data" == *"PGDMP-test-archive"* ]]
    ;;
  *) echo "Unexpected docker invocation: $*" >&2; exit 99 ;;
esac
DOCKER
chmod +x "$TMP_ROOT/bin/docker"
export PATH="$TMP_ROOT/bin:$PATH"
export ENV_FILE="$TMP_ROOT/test.env"
export BACKUP_DIR="$TMP_ROOT/backups"

"$ROOT/deploy/backup-postgres.sh"
mapfile -t dumps < <(find "$BACKUP_DIR" -maxdepth 1 -type f -name 'nexus-*.dump' -print)
[[ "${#dumps[@]}" -eq 1 ]]
(cd "$BACKUP_DIR" && sha256sum -c "$(basename "${dumps[0]}").sha256")

# An unreadable archive must never be published as a completed backup.
export FAKE_DOCKER_MODE=invalid
if "$ROOT/deploy/backup-postgres.sh"; then
  echo "Expected invalid archive validation to fail." >&2
  exit 1
fi
mapfile -t after_failure < <(find "$BACKUP_DIR" -maxdepth 1 -type f -name 'nexus-*.dump' -print)
[[ "${#after_failure[@]}" -eq 1 ]]
echo "Backup script tests passed."
