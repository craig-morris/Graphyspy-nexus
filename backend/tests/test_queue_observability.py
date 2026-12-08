from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.main import BackgroundTask, Base, User, build_queue_summary


def test_queue_summary_reports_counts_and_oldest_queued_age():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    with Session(engine) as db:
        user = User(username="metrics-owner", password_hash="unused", role="admin", is_active=True)
        db.add(user)
        db.flush()
        db.add_all([
            BackgroundTask(task_type="connector_health_snapshot", status="queued", created_by=user.id),
            BackgroundTask(task_type="connector_health_snapshot", status="running", created_by=user.id),
            BackgroundTask(task_type="connector_health_snapshot", status="succeeded", created_by=user.id),
            BackgroundTask(task_type="connector_health_snapshot", status="failed", created_by=user.id),
        ])
        db.flush()

        summary = build_queue_summary(db)

        assert summary["counts"] == {
            "queued": 1,
            "running": 1,
            "succeeded": 1,
            "failed": 1,
        }
        assert summary["total"] == 4
        assert summary["active"] == 2
        assert isinstance(summary["oldest_queued_age_seconds"], int)
        assert summary["oldest_queued_age_seconds"] >= 0

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_queue_summary_handles_empty_queue():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    with Session(engine) as db:
        summary = build_queue_summary(db)
        assert summary == {
            "counts": {},
            "total": 0,
            "active": 0,
            "oldest_queued_age_seconds": None,
        }

    Base.metadata.drop_all(engine)
    engine.dispose()
