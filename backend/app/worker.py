"""Durable, bounded worker for explicitly allowlisted internal tasks.

This worker does not execute assessment scopes or arbitrary commands. Its only
GraphSpy interaction is the fixed-path read-only health connector.
"""
import asyncio
import json
import logging
import os
import time
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select

from app.main import BackgroundTask, SessionLocal
from app.connectors.factory import get_graphspy_connector

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("nexus.worker")
POLL_SECONDS = max(1, int(os.getenv("WORKER_POLL_SECONDS", "2")))
LEASE_MINUTES = 10
MAX_BACKOFF_SECONDS = 300


def claim_task():
    now = datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        stmt = (
            select(BackgroundTask)
            .where(
                or_(
                    (BackgroundTask.status == "queued") & (BackgroundTask.available_at <= now),
                    (BackgroundTask.status == "running")
                    & or_(
                        BackgroundTask.locked_at.is_(None),
                        BackgroundTask.locked_at < now - timedelta(minutes=LEASE_MINUTES),
                    ),
                )
            )
            .order_by(BackgroundTask.available_at, BackgroundTask.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        task = db.scalar(stmt)
        if task is None:
            db.rollback()
            return None
        if task.attempts >= task.max_attempts:
            task.status = "failed"
            task.last_error = "Retry limit reached after worker lease expired."
            task.locked_at = None
            task.lease_token = None
            db.commit()
            return None
        token = str(uuid.uuid4())
        task.status = "running"
        task.attempts += 1
        task.locked_at = now
        task.lease_token = token
        db.commit()
        return task.id, task.task_type, task.attempts, task.max_attempts, token
    finally:
        db.close()


async def execute_task(task_type: str) -> dict:
    if task_type != "connector_health_snapshot":
        raise ValueError("Unsupported task type")
    snapshot = await get_graphspy_connector().fetch_snapshot()
    return {
        "connector": "graphspy",
        "state": snapshot.state,
        "checked_at": snapshot.checked_at.isoformat(),
        "message": snapshot.message,
    }


def finish_owned_task(task_id: int, lease_token: str, *, result: dict | None = None,
                      error: str | None = None, attempt: int = 1,
                      max_attempts: int = 1) -> bool:
    """Only the current lease owner may transition a running task."""
    db = SessionLocal()
    try:
        task = db.scalar(
            select(BackgroundTask)
            .where(BackgroundTask.id == task_id)
            .with_for_update()
        )
        if not task or task.status != "running" or task.lease_token != lease_token:
            db.rollback()
            log.info("task_result_ignored_stale_lease id=%s", task_id)
            return False

        task.locked_at = None
        task.lease_token = None
        if error is None:
            task.status = "succeeded"
            task.result = json.dumps(result or {}, separators=(",", ":"))
            task.last_error = ""
        else:
            task.last_error = error[:500]
            if attempt >= max_attempts:
                task.status = "failed"
            else:
                task.status = "queued"
                task.available_at = datetime.now(timezone.utc) + timedelta(
                    seconds=min(MAX_BACKOFF_SECONDS, 2 ** attempt)
                )
        db.commit()
        return True
    finally:
        db.close()


async def process_one() -> bool:
    claimed = claim_task()
    if claimed is None:
        return False
    task_id, task_type, attempt, max_attempts, lease_token = claimed
    try:
        result = await execute_task(task_type)
        if finish_owned_task(task_id, lease_token, result=result):
            log.info("task_completed id=%s type=%s", task_id, task_type)
    except Exception as exc:
        finish_owned_task(
            task_id, lease_token, error=str(exc), attempt=attempt,
            max_attempts=max_attempts,
        )
        log.warning("task_failed id=%s type=%s attempt=%s", task_id, task_type, attempt)
    return True


async def main():
    log.info("worker_started")
    while True:
        worked = await process_one()
        if not worked:
            await asyncio.sleep(POLL_SECONDS)


if __name__ == "__main__":
    asyncio.run(main())
