import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import main
from app.main import BackgroundTask, Base, User, ensure_background_task_capacity


def test_background_task_capacity_counts_queued_and_running_only(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(main, "MAX_ACTIVE_BACKGROUND_TASKS", 2)

    with Session(engine) as db:
        user = User(username="queue-owner", password_hash="unused", role="admin", is_active=True)
        db.add(user)
        db.flush()
        db.add_all([
            BackgroundTask(task_type="connector_health_snapshot", payload="{}", status="succeeded", created_by=user.id),
            BackgroundTask(task_type="connector_health_snapshot", payload="{}", status="queued", created_by=user.id),
        ])
        db.flush()

        # A completed task does not consume active queue capacity.
        ensure_background_task_capacity(db)

        db.add(BackgroundTask(task_type="connector_health_snapshot", payload="{}", status="running", created_by=user.id))
        db.flush()
        with pytest.raises(HTTPException) as exc:
            ensure_background_task_capacity(db)

        assert exc.value.status_code == 429
        assert exc.value.headers["Retry-After"] == "5"

    Base.metadata.drop_all(engine)
    engine.dispose()
