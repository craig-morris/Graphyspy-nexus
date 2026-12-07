"""Durable, bounded worker for explicitly allowlisted internal tasks.

This worker does not execute assessment scopes or arbitrary commands. Its only
GraphSpy interaction is the optional, fixed-path read-only health connector;
that connector remains disabled unless explicitly configured.
"""
import asyncio
import json
import logging
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select
from app.main import BackgroundTask, SessionLocal
from app.connectors.factory import get_graphspy_connector

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("nexus.worker")
POLL_SECONDS = max(1, int(__import__("os").getenv("WORKER_POLL_SECONDS", "2")))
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
                    (BackgroundTask.status == "running") & (BackgroundTask.locked_at < now - timedelta(minutes=LEASE_MINUTES)),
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
            db.commit()
            return None
        task.status = "running"
        task.attempts += 1
        task.locked_at = now
        db.commit()
        return task.id, task.task_type, task.attempts, task.max_attempts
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

async def process_one() -> bool:
    claimed = claim_task()
    if claimed is None:
        return False
    task_id, task_type, attempt, max_attempts = claimed
    try:
        result = await execute_task(task_type)
        db = SessionLocal()
        try:
            task = db.get(BackgroundTask, task_id)
            if task and task.status == "running":
                task.status = "succeeded"
                task.result = json.dumps(result, separators=(",", ":"))
                task.last_error = ""
                task.locked_at = None
                db.commit()
        finally:
            db.close()
        log.info("task_completed id=%s type=%s", task_id, task_type)
    except Exception as exc:
        db = SessionLocal()
        try:
            task = db.get(BackgroundTask, task_id)
            if task and task.status == "running":
                task.locked_at = None
                task.last_error = str(exc)[:500]
                if attempt >= max_attempts:
                    task.status = "failed"
                else:
                    task.status = "queued"
                    task.available_at = datetime.now(timezone.utc) + timedelta(seconds=min(MAX_BACKOFF_SECONDS, 2 ** attempt))
                db.commit()
        finally:
            db.close()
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
