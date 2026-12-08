from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app import worker
from app.main import BackgroundTask, Base, User


def test_expired_or_unlocked_running_task_is_reclaimed_and_old_owner_is_fenced(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    SessionForTest = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(worker, "SessionLocal", SessionForTest)

    with SessionForTest() as db:
        user = User(username="lease-owner", password_hash="unused", role="admin", is_active=True)
        db.add(user)
        db.flush()
        task = BackgroundTask(
            task_type="connector_health_snapshot",
            payload="{}",
            status="running",
            attempts=1,
            max_attempts=5,
            locked_at=None,
            lease_token="previous-owner",
            created_by=user.id,
        )
        db.add(task)
        db.commit()
        task_id = task.id

    claimed = worker.claim_task()
    assert claimed is not None
    claimed_id, _, attempt, max_attempts, new_token = claimed
    assert claimed_id == task_id
    assert attempt == 2
    assert max_attempts == 5
    assert new_token != "previous-owner"

    # A worker whose lease was replaced cannot write a result or alter status.
    assert worker.finish_owned_task(
        task_id, "previous-owner", result={"state": "stale"}
    ) is False

    with SessionForTest() as db:
        task = db.scalar(select(BackgroundTask).where(BackgroundTask.id == task_id))
        assert task.status == "running"
        assert task.lease_token == new_token
        assert task.result == ""

    # The current owner can complete the task normally.
    assert worker.finish_owned_task(
        task_id, new_token, result={"state": "ok"}
    ) is True

    with SessionForTest() as db:
        task = db.scalar(select(BackgroundTask).where(BackgroundTask.id == task_id))
        assert task.status == "succeeded"
        assert task.lease_token is None
        assert '"state":"ok"' in task.result

    Base.metadata.drop_all(engine)
    engine.dispose()
