#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

: "${S3_BUCKET:?Set S3_BUCKET in /etc/graphspy-nexus-backup.env}"
S3_PREFIX="${S3_PREFIX:-nexus/postgres}"
AWS_REGION="${AWS_REGION:-us-east-2}"
AWS_CLI="${AWS_CLI:-aws}"
BACKUP_SCRIPT="${BACKUP_SCRIPT:-$ROOT/deploy/backup-postgres.sh}"

if ! command -v "$AWS_CLI" >/dev/null 2>&1; then
  echo "AWS CLI is required for off-site backups." >&2
  exit 1
fi
if [[ ! -x "$BACKUP_SCRIPT" ]]; then
  echo "PostgreSQL backup script is missing or not executable: $BACKUP_SCRIPT" >&2
  exit 1
fi
if [[ ! "$S3_BUCKET" =~ ^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$ ]]; then
  echo "S3_BUCKET does not look like a valid S3 bucket name." >&2
  exit 1
fi
S3_PREFIX="${S3_PREFIX#/}"
S3_PREFIX="${S3_PREFIX%/}"
if [[ -z "$S3_PREFIX" || "$S3_PREFIX" == *".."* ]]; then
  echo "S3_PREFIX must be a non-empty safe prefix." >&2
  exit 1
fi

# Use the EC2 instance profile; do not place AWS access keys in files or env.
"$AWS_CLI" sts get-caller-identity --region "$AWS_REGION" >/dev/null

BACKUP_OUTPUT="$("$BACKUP_SCRIPT")"
printf '%s\n' "$BACKUP_OUTPUT"
BACKUP="$(printf '%s\n' "$BACKUP_OUTPUT" | sed -n 's/^Backup created: //p' | tail -n 1)"
if [[ -z "$BACKUP" || ! -s "$BACKUP" || ! -s "$BACKUP.sha256" ]]; then
  echo "Local backup or checksum was not produced; refusing S3 upload." >&2
  exit 1
fi

BASENAME="$(basename "$BACKUP")"
S3_BASE="s3://$S3_BUCKET/$S3_PREFIX/$BASENAME"
SHA256="$(awk 'NR==1 {print $1}' "$BACKUP.sha256")"
if [[ ! "$SHA256" =~ ^[a-fA-F0-9]{64}$ ]]; then
  echo "Local SHA-256 sidecar is invalid." >&2
  exit 1
fi

"$AWS_CLI" s3 cp "$BACKUP" "$S3_BASE" --region "$AWS_REGION" --sse AES256 --metadata "sha256=$SHA256" --only-show-errors
"$AWS_CLI" s3 cp "$BACKUP.sha256" "$S3_BASE.sha256" --region "$AWS_REGION" --sse AES256 --only-show-errors

REMOTE_SIZE="$("$AWS_CLI" s3api head-object --bucket "$S3_BUCKET" --key "$S3_PREFIX/$BASENAME" --region "$AWS_REGION" --query ContentLength --output text)"
REMOTE_ENCRYPTION="$("$AWS_CLI" s3api head-object --bucket "$S3_BUCKET" --key "$S3_PREFIX/$BASENAME" --region "$AWS_REGION" --query ServerSideEncryption --output text)"
REMOTE_SHA256="$("$AWS_CLI" s3api head-object --bucket "$S3_BUCKET" --key "$S3_PREFIX/$BASENAME" --region "$AWS_REGION" --query Metadata.sha256 --output text)"
LOCAL_SIZE="$(wc -c < "$BACKUP" | tr -d ' ')"
if [[ "$REMOTE_SIZE" != "$LOCAL_SIZE" || "$REMOTE_ENCRYPTION" != "AES256" || "$REMOTE_SHA256" != "$SHA256" ]]; then
  echo "S3 verification failed (size, encryption, or SHA-256 metadata mismatch)." >&2
  exit 1
fi

echo "Off-site backup verified: $S3_BASE"
echo "Encryption: $REMOTE_ENCRYPTION; size: $REMOTE_SIZE bytes; SHA-256: $SHA256"
