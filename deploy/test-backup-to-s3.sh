#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_ROOT="$(mktemp -d)"
trap 'rm -rf "$TMP_ROOT"' EXIT
mkdir -p "$TMP_ROOT/bin" "$TMP_ROOT/backups"
touch "$TMP_ROOT/test.env"
cat > "$TMP_ROOT/backup-postgres.sh" <<'BACKUP'
#!/usr/bin/env bash
set -Eeuo pipefail
printf 'PGDMP-offsite-test\n' > "$BACKUP_DIR/nexus-test.dump"
HASH="$(sha256sum "$BACKUP_DIR/nexus-test.dump" | awk '{print $1}')"
printf '%s  %s\n' "$HASH" "nexus-test.dump" > "$BACKUP_DIR/nexus-test.dump.sha256"
echo "Backup created: $BACKUP_DIR/nexus-test.dump"
echo "Checksum: $BACKUP_DIR/nexus-test.dump.sha256"
BACKUP
chmod +x "$TMP_ROOT/backup-postgres.sh"
cat > "$TMP_ROOT/bin/aws" <<'AWS'
#!/usr/bin/env bash
set -Eeuo pipefail
case "$*" in
  "sts get-caller-identity --region us-east-2") exit 0 ;;
  "s3 cp s3://nexus-backups-test/nexus/postgres/nexus-old.dump.sha256 - --region us-east-2")
    cat "$BACKUP_DIR/nexus-old.dump.sha256"
    ;;
  *"s3 cp "*)
    [[ "$*" == *"--sse AES256"* ]]
    [[ "$*" == *"--only-show-errors"* ]]
    exit 0
    ;;
  *"s3api head-object"*"--query ContentLength"*)
    wc -c < "$BACKUP_DIR/nexus-test.dump" | tr -d ' '
    ;;
  *"s3api head-object"*"--query ServerSideEncryption"*) echo AES256 ;;
  *"s3api head-object"*"--query Metadata.sha256"*)
    awk 'NR==1 {print $1}' "$BACKUP_DIR/nexus-test.dump.sha256"
    ;;
  *) echo "Unexpected AWS CLI invocation: $*" >&2; exit 99 ;;
esac
AWS
chmod +x "$TMP_ROOT/bin/aws"
# An old local backup with a valid S3-equivalent checksum should be pruned.
printf 'PGDMP-offsite-test\n' > "$TMP_ROOT/backups/nexus-old.dump"
HASH="$(sha256sum "$TMP_ROOT/backups/nexus-old.dump" | awk '{print $1}')"
printf '%s  %s\n' "$HASH" "nexus-old.dump" > "$TMP_ROOT/backups/nexus-old.dump.sha256"
touch -d '10 days ago' "$TMP_ROOT/backups/nexus-old.dump" "$TMP_ROOT/backups/nexus-old.dump.sha256"
export PATH="$TMP_ROOT/bin:$PATH"
export S3_BUCKET="nexus-backups-test"
export S3_PREFIX="nexus/postgres"
export AWS_REGION="us-east-2"
export BACKUP_DIR="$TMP_ROOT/backups"
export BACKUP_SCRIPT="$TMP_ROOT/backup-postgres.sh"
export LOCAL_BACKUP_RETENTION_DAYS=7
export ENV_FILE="$TMP_ROOT/test.env"
bash "$ROOT/deploy/backup-to-s3.sh"
[[ ! -e "$TMP_ROOT/backups/nexus-old.dump" ]]
[[ ! -e "$TMP_ROOT/backups/nexus-old.dump.sha256" ]]
[[ -s "$TMP_ROOT/backups/nexus-test.dump" ]]
echo "S3 upload verification and safe local retention tests passed."
