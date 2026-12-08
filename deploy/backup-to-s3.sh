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

# Prune only old local backups whose dump and checksum are still verifiably
# present in S3. A failed or incomplete upload always leaves the local copy.
LOCAL_BACKUP_RETENTION_DAYS="${LOCAL_BACKUP_RETENTION_DAYS:-7}"
BACKUP_DIR="${BACKUP_DIR:-$ROOT/deploy/backups}"
if [[ ! "$LOCAL_BACKUP_RETENTION_DAYS" =~ ^[1-9][0-9]*$ ]] || (( LOCAL_BACKUP_RETENTION_DAYS > 365 )); then
  echo "LOCAL_BACKUP_RETENTION_DAYS must be an integer from 1 to 365." >&2
  exit 1
fi

while IFS= read -r -d '' OLD_BACKUP; do
  OLD_NAME="$(basename "$OLD_BACKUP")"
  OLD_CHECKSUM="$OLD_BACKUP.sha256"
  [[ -s "$OLD_CHECKSUM" ]] || { echo "Keeping $OLD_NAME: local checksum is missing."; continue; }
  OLD_HASH="$(awk 'NR==1 {print $1}' "$OLD_CHECKSUM")"
  [[ "$OLD_HASH" =~ ^[a-fA-F0-9]{64}$ ]] || { echo "Keeping $OLD_NAME: local checksum is invalid."; continue; }
  if ! (cd "$(dirname "$OLD_BACKUP")" && sha256sum --check --status "$(basename "$OLD_CHECKSUM")"); then
    echo "Keeping $OLD_NAME: local checksum validation failed."
    continue
  fi

  OLD_KEY="$S3_PREFIX/$OLD_NAME"
  OLD_SIZE="$(wc -c < "$OLD_BACKUP" | tr -d ' ')"
  if ! OLD_REMOTE_SIZE="$("$AWS_CLI" s3api head-object --bucket "$S3_BUCKET" --key "$OLD_KEY" --region "$AWS_REGION" --query ContentLength --output text 2>/dev/null)" ||
     ! OLD_REMOTE_ENCRYPTION="$("$AWS_CLI" s3api head-object --bucket "$S3_BUCKET" --key "$OLD_KEY" --region "$AWS_REGION" --query ServerSideEncryption --output text 2>/dev/null)" ||
     ! OLD_REMOTE_HASH="$("$AWS_CLI" s3api head-object --bucket "$S3_BUCKET" --key "$OLD_KEY" --region "$AWS_REGION" --query Metadata.sha256 --output text 2>/dev/null)"; then
    echo "Keeping $OLD_NAME: matching S3 object could not be verified."
    continue
  fi
  if [[ "$OLD_REMOTE_SIZE" != "$OLD_SIZE" || "$OLD_REMOTE_ENCRYPTION" != "AES256" || "$OLD_REMOTE_HASH" != "$OLD_HASH" ]]; then
    echo "Keeping $OLD_NAME: S3 size, encryption or checksum metadata does not match."
    continue
  fi

  # Also require the S3 checksum sidecar to exist and match byte-for-byte.
  if ! "$AWS_CLI" s3 cp "s3://$S3_BUCKET/$OLD_KEY.sha256" - --region "$AWS_REGION" 2>/dev/null | cmp -s "$OLD_CHECKSUM" -; then
    echo "Keeping $OLD_NAME: S3 checksum sidecar is missing or does not match."
    continue
  fi

  rm -f -- "$OLD_BACKUP" "$OLD_CHECKSUM"
  echo "Pruned verified local backup older than $LOCAL_BACKUP_RETENTION_DAYS days: $OLD_NAME"
done < <(find "$BACKUP_DIR" -maxdepth 1 -type f -name 'nexus-*.dump' -mtime "+$LOCAL_BACKUP_RETENTION_DAYS" -print0)
