# Production PostgreSQL off-site backup runbook

This runbook prepares encrypted backups of the Nexus PostgreSQL database in a private S3 bucket. It does not create AWS resources or change a live VPS by itself.

## Design

- The existing `deploy/backup-postgres.sh` creates and validates a custom-format PostgreSQL dump and SHA-256 sidecar.
- `deploy/backup-to-s3.sh` uploads both files using the EC2 instance profile (no long-lived AWS access keys), explicitly requests SSE-S3 encryption, and verifies the remote object's size, encryption and SHA-256 metadata.
- A systemd oneshot service and persistent timer schedule the upload daily at 02:17 UTC, with up to five minutes of randomized delay.
- S3 bucket versioning and a lifecycle rule provide recovery from accidental object replacement/deletion. The lifecycle template proposes 90 days for current objects and 90 days for noncurrent versions; review and approve those retention periods before applying it.
- The local backup directory remains mode 0700 and dump/checksum files mode 0600. After a successful upload, the uploader prunes local dump/checksum pairs older than seven days by default, but only when the S3 dump size, AES256 encryption, SHA-256 metadata and checksum sidecar all verify. Missing or mismatched remote copies are retained locally. Set `LOCAL_BACKUP_RETENTION_DAYS` in `/etc/graphspy-nexus-backup.env` to an integer from 1 to 365 to override the local retention window. S3 lifecycle retention remains independently set to 90 days.

## 1. Create and secure a dedicated bucket

Choose a globally unique bucket name and record it. The Nexus EC2 instance is in `us-east-2`; keep the bucket in that region unless there is a documented residency or recovery reason not to.

```bash
export AWS_REGION=us-east-2
export BACKUP_BUCKET='REPLACE_WITH_GLOBALLY_UNIQUE_BUCKET_NAME'

aws s3api create-bucket --bucket "$BACKUP_BUCKET" --region "$AWS_REGION" --create-bucket-configuration LocationConstraint="$AWS_REGION"
aws s3api put-public-access-block --bucket "$BACKUP_BUCKET" --region "$AWS_REGION" --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-ownership-controls --bucket "$BACKUP_BUCKET" --region "$AWS_REGION" --ownership-controls 'Rules=[{ObjectOwnership=BucketOwnerEnforced}]'
aws s3api put-bucket-encryption --bucket "$BACKUP_BUCKET" --region "$AWS_REGION" --server-side-encryption-configuration 'Rules=[{ApplyServerSideEncryptionByDefault={SSEAlgorithm=AES256},BucketKeyEnabled=false}]'
aws s3api put-bucket-versioning --bucket "$BACKUP_BUCKET" --region "$AWS_REGION" --versioning-configuration Status=Enabled
```

The approved retention target is 90 days for current objects and 90 days for noncurrent versions. Apply the lifecycle configuration only after the bucket and role are configured and the retention policy has been confirmed:

```bash
aws s3api put-bucket-lifecycle-configuration --bucket "$BACKUP_BUCKET" --region "$AWS_REGION" --lifecycle-configuration file://deploy/aws/backup-lifecycle.json
```

## 2. Give the Nexus EC2 instance a narrowly scoped role

Attach an instance profile to the Nexus EC2 instance. Do not store access keys in `.env`, systemd files, shell history, or the repository.

Replace `REPLACE_WITH_BACKUP_BUCKET` in `deploy/aws/graphspy-nexus-backup-policy.json` with the bucket name, then attach that policy to the instance role. It grants object read/write only under `nexus/postgres/`; `GetObject` also authorizes the script's `HeadObject` verification request. The role does not grant bucket administration or delete permissions.

Confirm the instance role can be assumed from the Nexus VPS:

```bash
aws sts get-caller-identity --region us-east-2
```

## 3. Configure the Nexus VPS

Run on the Nexus VPS after the reviewed repository changes have been merged and pulled. This assumes the existing checkout at `/opt/graphspy-nexus`.

Install AWS CLI v2 using the official AWS installation instructions for the VPS operating system. Then create a root-only environment file (replace the bucket name):

```bash
sudo install -m 600 /dev/null /etc/graphspy-nexus-backup.env
sudo tee /etc/graphspy-nexus-backup.env >/dev/null <<'EOF'
S3_BUCKET=REPLACE_WITH_GLOBALLY_UNIQUE_BUCKET_NAME
S3_PREFIX=nexus/postgres
AWS_REGION=us-east-2
EOF
sudo chmod 600 /etc/graphspy-nexus-backup.env
```

Install the service and timer:

```bash
sudo install -m 644 deploy/systemd/graphspy-nexus-backup.service /etc/systemd/system/
sudo install -m 644 deploy/systemd/graphspy-nexus-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
```

Before enabling the timer, run one manual backup and confirm the remote object is present and encrypted:

```bash
sudo systemctl start graphspy-nexus-backup.service
sudo systemctl status graphspy-nexus-backup.service --no-pager
aws s3 ls "s3://REPLACE_WITH_GLOBALLY_UNIQUE_BUCKET_NAME/nexus/postgres/" --region us-east-2
```

Only after the manual upload succeeds, enable the schedule:

```bash
sudo systemctl enable --now graphspy-nexus-backup.timer
systemctl list-timers graphspy-nexus-backup.timer
```

Review logs with `sudo journalctl -u graphspy-nexus-backup.service`. Successfully verified local backups older than the configured local retention window are removed after upload; files without a matching verified S3 dump and checksum are kept. The timer runs daily at 02:17 UTC with a randomized delay of up to five minutes and catches up after downtime.

## 4. Recovery drill

For a recovery test, download one selected S3 dump and its checksum sidecar into the private local backup directory, verify the checksum, then run the existing isolated restore test. Do not restore over the live `nexus` database as part of a routine drill.

```bash
cd /opt/graphspy-nexus
sudo install -d -m 700 deploy/backups
sudo aws s3 cp 's3://REPLACE_WITH_GLOBALLY_UNIQUE_BUCKET_NAME/nexus/postgres/CHOOSE_BACKUP.dump' deploy/backups/ --region us-east-2
sudo aws s3 cp 's3://REPLACE_WITH_GLOBALLY_UNIQUE_BUCKET_NAME/nexus/postgres/CHOOSE_BACKUP.dump.sha256' deploy/backups/ --region us-east-2
sudo chown root:root deploy/backups/CHOOSE_BACKUP.dump*
sudo chmod 600 deploy/backups/CHOOSE_BACKUP.dump*
sudo bash deploy/test-restore.sh deploy/backups/CHOOSE_BACKUP.dump
```

The restore script creates a uniquely named temporary database, checks the Alembic revision and user count, and drops the temporary database on exit. Record the backup timestamp, restore duration and result. A production disaster recovery plan should also record how to provision a replacement host and restore service configuration.

## Operational approval gates

- Confirm the bucket name and region before creating AWS resources.
- Confirm the EC2 instance profile and attach only the supplied least-privilege object policy.
- Apply 90-day current-object and 90-day noncurrent-version retention only after confirming the bucket and lifecycle configuration.
- Run and verify a manual backup before enabling the timer.
- Keep assessment execution disabled; this backup workflow does not change the GraphSpy integration or either application's execution scope.
