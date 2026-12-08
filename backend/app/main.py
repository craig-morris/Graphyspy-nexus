import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Generator

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy import text as sql_text
from redis.exceptions import RedisError
from .hardening import RequestHardeningMiddleware
from .connectors.factory import get_graphspy_connector

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://nexus:nexus@db:5432/nexus")
BOOTSTRAP_TOKEN = os.getenv("BOOTSTRAP_TOKEN", "")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true").lower() == "true"
SESSION_HOURS = max(1, min(int(os.getenv("SESSION_HOURS", "12")), 72))
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
MAX_ACTIVE_BACKGROUND_TASKS = max(1, min(int(os.getenv("MAX_ACTIVE_BACKGROUND_TASKS", "25")), 1000))
engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
hasher = PasswordHasher()
# Perform an Argon2 verification even for unknown/disabled usernames so login
# timing does not trivially disclose whether an account exists.
DUMMY_PASSWORD_HASH = hasher.hash(secrets.token_urlsafe(32))

class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="operator")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class SessionRecord(Base):
    __tablename__ = "sessions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    csrf_hash: Mapped[str] = mapped_column(String(64))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class AssessmentJob(Base):
    __tablename__ = "assessment_jobs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(160))
    scope: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(24), default="draft")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

class BackgroundTask(Base):
    __tablename__ = "background_tasks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    task_type: Mapped[str] = mapped_column(String(64), index=True)
    payload: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(24), default="queued", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lease_token: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    result: Mapped[str] = mapped_column(Text, default="")
    last_error: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    action: Mapped[str] = mapped_column(String(80))
    object_type: Mapped[str] = mapped_column(String(40))
    object_id: Mapped[str] = mapped_column(String(80), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

app = FastAPI(title="GraphSpy Nexus API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=[FRONTEND_ORIGIN], allow_credentials=True, allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"])
app.add_middleware(RequestHardeningMiddleware)

class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=80, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=14, max_length=256)
    bootstrap_token: str | None = None

class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=80, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=14, max_length=256)
    role: str = Field(default="operator", pattern=r"^(admin|operator|viewer)$")

class UserStatusUpdate(BaseModel):
    is_active: bool

class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=14, max_length=256)

class JobCreate(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    scope: str = Field(min_length=3, max_length=500)
    notes: str = Field(default="", max_length=5000)

class JobUpdate(BaseModel):
    status: str | None = None
    notes: str | None = Field(default=None, max_length=5000)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()

def audit(db: Session, user_id: int | None, action: str, object_type: str, object_id: str = "") -> None:
    db.add(AuditEvent(user_id=user_id, action=action, object_type=object_type, object_id=object_id))

def ensure_background_task_capacity(db: Session) -> None:
    """Serialize queue admission on PostgreSQL and enforce a global active-task cap."""
    if db.get_bind().dialect.name == "postgresql":
        # Transaction-scoped lock prevents concurrent API workers from exceeding the cap.
        db.execute(sql_text("SELECT pg_advisory_xact_lock(1313166677)"))
    active_count = db.scalar(
        select(func.count()).select_from(BackgroundTask).where(
            BackgroundTask.status.in_(("queued", "running"))
        )
    ) or 0
    if active_count >= MAX_ACTIVE_BACKGROUND_TASKS:
        raise HTTPException(
            status_code=429,
            detail="Background task queue is at capacity. Try again shortly.",
            headers={"Retry-After": "5"},
        )

def current_session(request: Request, db: Session = Depends(get_db)) -> tuple[User, SessionRecord]:
    raw = request.cookies.get("nexus_session", "")
    if not raw:
        raise HTTPException(401, "Authentication required")
    record = db.scalar(select(SessionRecord).where(SessionRecord.token_hash == digest(raw)))
    now = datetime.now(timezone.utc)
    if not record or record.expires_at.replace(tzinfo=timezone.utc) <= now:
        raise HTTPException(401, "Session expired")
    user = db.get(User, record.user_id)
    if not user or not user.is_active:
        raise HTTPException(401, "Invalid or disabled account")
    return user, record

def require_role(auth: tuple[User, SessionRecord], *allowed: str) -> tuple[User, SessionRecord]:
    user, record = auth
    if user.role not in allowed:
        raise HTTPException(403, "Your account does not have permission to perform this action")
    return user, record

def require_csrf(request: Request, record: SessionRecord) -> None:
    supplied = request.headers.get("X-CSRF-Token", "")
    if not supplied or not hmac.compare_digest(digest(supplied), record.csrf_hash):
        raise HTTPException(403, "CSRF validation failed")

def set_session(response: Response, user: User, db: Session) -> str:
    token = secrets.token_urlsafe(48)
    csrf = secrets.token_urlsafe(32)
    db.add(SessionRecord(token_hash=digest(token), csrf_hash=digest(csrf), user_id=user.id, expires_at=datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)))
    response.set_cookie("nexus_session", token, httponly=True, secure=COOKIE_SECURE, samesite="strict", max_age=SESSION_HOURS * 3600, path="/")
    return csrf

@app.get("/health/live")
def health_live():
    return {"status": "ok", "service": "nexus-api"}

@app.get("/health/ready")
def health_ready():
    try:
        with engine.connect() as connection:
            connection.execute(sql_text("SELECT 1"))
    except Exception:
        raise HTTPException(503, "Database unavailable")
    redis_url = os.getenv("REDIS_URL", "")
    if redis_url:
        import redis as redis_sync
        client = redis_sync.Redis.from_url(redis_url, socket_connect_timeout=1, socket_timeout=1)
        try:
            client.ping()
        except RedisError:
            raise HTTPException(503, "Coordination service unavailable")
        finally:
            client.close()
    return {"status": "ready", "service": "nexus-api"}

@app.get("/health")
def health():
    return health_live()

@app.post("/api/auth/bootstrap")
def bootstrap(payload: Credentials, response: Response, db: Session = Depends(get_db)):
    if not BOOTSTRAP_TOKEN or not payload.bootstrap_token or not hmac.compare_digest(payload.bootstrap_token, BOOTSTRAP_TOKEN):
        raise HTTPException(403, "Bootstrap is disabled or token is invalid")
    if db.scalar(select(User.id).limit(1)) is not None:
        raise HTTPException(409, "Administrator already exists; bootstrap is closed")
    user = User(username=payload.username, password_hash=hasher.hash(payload.password), role="admin", is_active=True)
    db.add(user)
    db.flush()
    csrf = set_session(response, user, db)
    audit(db, user.id, "auth.bootstrap", "user", str(user.id))
    db.commit()
    response.headers["X-CSRF-Token"] = csrf
    return {"username": user.username, "csrf_token": csrf}

def verify_login_password(user: User | None, password: str) -> bool:
    """Verify a real or dummy Argon2 hash without disclosing account existence."""
    candidate_hash = user.password_hash if user and user.is_active else DUMMY_PASSWORD_HASH
    try:
        password_matches = hasher.verify(candidate_hash, password)
    except VerificationError:
        password_matches = False
    return bool(user and user.is_active and password_matches)


@app.post("/api/auth/login")
def login(payload: Credentials, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == payload.username))
    if not verify_login_password(user, payload.password):
        raise HTTPException(401, "Invalid username or password")
    csrf = set_session(response, user, db)
    audit(db, user.id, "auth.login", "user", str(user.id))
    db.commit()
    response.headers["X-CSRF-Token"] = csrf
    return {"username": user.username, "role": user.role, "csrf_token": csrf}

@app.get("/api/auth/me")
def me(auth=Depends(current_session)):
    user, _ = auth
    return {"username": user.username, "role": user.role}

@app.post("/api/auth/csrf")
def rotate_csrf(db: Session = Depends(get_db), auth=Depends(current_session)):
    user, record = auth
    csrf = secrets.token_urlsafe(32)
    record.csrf_hash = digest(csrf)
    db.commit()
    return {"csrf_token": csrf}

@app.post("/api/auth/password")
def change_password(payload: PasswordChange, request: Request, response: Response, db: Session = Depends(get_db), auth=Depends(current_session)):
    user, current = auth
    require_csrf(request, current)
    try:
        valid = hasher.verify(user.password_hash, payload.current_password)
    except VerifyMismatchError:
        valid = False
    if not valid:
        raise HTTPException(403, "Current password is incorrect")
    if hmac.compare_digest(payload.current_password, payload.new_password):
        raise HTTPException(422, "New password must be different")
    user.password_hash = hasher.hash(payload.new_password)
    db.query(SessionRecord).filter(
        SessionRecord.user_id == user.id,
        SessionRecord.id != current.id,
    ).delete(synchronize_session=False)
    csrf = secrets.token_urlsafe(32)
    current.csrf_hash = digest(csrf)
    audit(db, user.id, "auth.password_changed", "user", str(user.id))
    db.commit()
    response.headers["X-CSRF-Token"] = csrf
    return {"ok": True, "csrf_token": csrf, "other_sessions_revoked": True}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db), auth=Depends(current_session)):
    user, record = auth
    require_csrf(request, record)
    db.delete(record)
    audit(db, user.id, "auth.logout", "user", str(user.id))
    db.commit()
    response.delete_cookie("nexus_session", path="/")
    return {"ok": True}

@app.get("/api/auth/sessions")
def list_my_sessions(db: Session = Depends(get_db), auth=Depends(current_session)):
    user, current = auth
    now = datetime.now(timezone.utc)
    rows = db.scalars(
        select(SessionRecord).where(
            SessionRecord.user_id == user.id,
            SessionRecord.expires_at > now,
        ).order_by(SessionRecord.created_at.desc())
    ).all()
    return [{"id": row.id, "current": row.id == current.id, "created_at": row.created_at.isoformat(), "expires_at": row.expires_at.isoformat()} for row in rows]


@app.delete("/api/auth/sessions/{session_id}")
def revoke_my_session(session_id: int, request: Request, db: Session = Depends(get_db), auth=Depends(current_session)):
    user, current = auth
    require_csrf(request, current)
    target = db.get(SessionRecord, session_id)
    if not target or target.user_id != user.id:
        raise HTTPException(404, "Session not found")
    was_current = target.id == current.id
    db.delete(target)
    audit(db, user.id, "session.revoked", "session", str(session_id))
    db.commit()
    return {"ok": True, "current_session": was_current}


@app.post("/api/admin/users/{target_user_id}/revoke-sessions")
def revoke_user_sessions(target_user_id: int, request: Request, db: Session = Depends(get_db), auth=Depends(current_session)):
    actor, record = require_role(auth, "admin")
    require_csrf(request, record)
    target = db.get(User, target_user_id)
    if not target:
        raise HTTPException(404, "User not found")
    result = db.execute(
        select(SessionRecord).where(SessionRecord.user_id == target.id)
    )
    sessions = result.scalars().all()
    count = len(sessions)
    for session in sessions:
        db.delete(session)
    audit(db, actor.id, "user.sessions_revoked", "user", str(target.id))
    db.commit()
    return {"ok": True, "revoked": count}


@app.get("/api/admin/users")
def list_users(db: Session = Depends(get_db), auth=Depends(current_session)):
    require_role(auth, "admin")
    rows = db.scalars(select(User).order_by(User.created_at.asc())).all()
    return [{"id": row.id, "username": row.username, "role": row.role, "is_active": row.is_active, "created_at": row.created_at.isoformat()} for row in rows]

@app.post("/api/admin/users", status_code=201)
def create_user(payload: UserCreate, request: Request, db: Session = Depends(get_db), auth=Depends(current_session)):
    user, record = require_role(auth, "admin")
    require_csrf(request, record)
    if db.scalar(select(User.id).where(User.username == payload.username)) is not None:
        raise HTTPException(409, "Username already exists")
    created = User(username=payload.username, password_hash=hasher.hash(payload.password), role=payload.role, is_active=True)
    db.add(created)
    db.flush()
    audit(db, user.id, "user.created", "user", str(created.id))
    db.commit()
    return {"id": created.id, "username": created.username, "role": created.role, "is_active": created.is_active}

@app.patch("/api/admin/users/{target_user_id}/status")
def update_user_status(target_user_id: int, payload: UserStatusUpdate, request: Request, db: Session = Depends(get_db), auth=Depends(current_session)):
    actor, record = require_role(auth, "admin")
    require_csrf(request, record)
    target = db.get(User, target_user_id)
    if not target:
        raise HTTPException(404, "User not found")
    if target.id == actor.id and not payload.is_active:
        raise HTTPException(409, "You cannot disable your own administrator account")
    if target.role == "admin" and target.is_active and not payload.is_active:
        admin_count = len(db.scalars(select(User.id).where(User.role == "admin", User.is_active.is_(True))).all())
        if admin_count <= 1:
            raise HTTPException(409, "The last active administrator cannot be disabled")
    target.is_active = payload.is_active
    if not payload.is_active:
        db.query(SessionRecord).filter(SessionRecord.user_id == target.id).delete(synchronize_session=False)
        audit(db, actor.id, "user.sessions_revoked", "user", str(target.id))
    audit(db, actor.id, "user.enabled" if payload.is_active else "user.disabled", "user", str(target.id))
    db.commit()
    return {"id": target.id, "username": target.username, "role": target.role, "is_active": target.is_active}

@app.get("/api/jobs")
def list_jobs(db: Session = Depends(get_db), auth=Depends(current_session)):
    rows = db.scalars(select(AssessmentJob).order_by(AssessmentJob.created_at.desc()).limit(200)).all()
    return [{"id": x.id, "title": x.title, "scope": x.scope, "status": x.status, "notes": x.notes, "created_at": x.created_at.isoformat()} for x in rows]

@app.post("/api/jobs", status_code=201)
def create_job(payload: JobCreate, request: Request, db: Session = Depends(get_db), auth=Depends(current_session)):
    user, record = require_role(auth, "admin", "operator")
    require_csrf(request, record)
    job = AssessmentJob(title=payload.title, scope=payload.scope, notes=payload.notes, created_by=user.id)
    db.add(job)
    db.flush()
    audit(db, user.id, "job.created", "assessment_job", str(job.id))
    db.commit()
    return {"id": job.id, "title": job.title, "scope": job.scope, "status": job.status, "notes": job.notes}

@app.patch("/api/jobs/{job_id}")
def update_job(job_id: int, payload: JobUpdate, request: Request, db: Session = Depends(get_db), auth=Depends(current_session)):
    user, record = require_role(auth, "admin", "operator")
    require_csrf(request, record)
    job = db.get(AssessmentJob, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if payload.status is not None:
        if payload.status not in {"draft", "approved", "running", "completed", "cancelled"}:
            raise HTTPException(422, "Invalid status")
        job.status = payload.status
    if payload.notes is not None:
        job.notes = payload.notes
    audit(db, user.id, "job.updated", "assessment_job", str(job.id))
    db.commit()
    return {"id": job.id, "title": job.title, "scope": job.scope, "status": job.status, "notes": job.notes}

@app.post("/api/tasks/connector-health", status_code=202)
def enqueue_connector_health(request: Request, db: Session = Depends(get_db), auth=Depends(current_session)):
    user, record = require_role(auth, "admin", "operator")
    require_csrf(request, record)
    ensure_background_task_capacity(db)
    task = BackgroundTask(task_type="connector_health_snapshot", payload="{}", created_by=user.id)
    db.add(task)
    db.flush()
    audit(db, user.id, "task.queued", "background_task", str(task.id))
    db.commit()
    return {"id": task.id, "status": task.status, "task_type": task.task_type}

@app.get("/api/tasks")
def list_tasks(db: Session = Depends(get_db), auth=Depends(current_session)):
    rows = db.scalars(select(BackgroundTask).order_by(BackgroundTask.created_at.desc()).limit(100)).all()
    return [{"id": row.id, "task_type": row.task_type, "status": row.status, "attempts": row.attempts, "created_at": row.created_at.isoformat(), "result": row.result, "last_error": row.last_error} for row in rows]

def build_queue_summary(db: Session) -> dict:
    """Return aggregate queue health without exposing task payloads or errors."""
    rows = db.execute(
        select(BackgroundTask.status, func.count())
        .group_by(BackgroundTask.status)
    ).all()
    counts = {status: count for status, count in rows}
    queued = counts.get("queued", 0)
    running = counts.get("running", 0)
    oldest_queued = db.scalar(
        select(func.min(BackgroundTask.created_at)).where(BackgroundTask.status == "queued")
    )
    oldest_queued_age_seconds = None
    if oldest_queued is not None:
        if oldest_queued.tzinfo is None:
            oldest_queued = oldest_queued.replace(tzinfo=timezone.utc)
        oldest_queued_age_seconds = max(
            0, int((datetime.now(timezone.utc) - oldest_queued).total_seconds())
        )
    return {
        "counts": counts,
        "total": sum(counts.values()),
        "active": queued + running,
        "oldest_queued_age_seconds": oldest_queued_age_seconds,
    }


@app.get("/api/admin/queue-summary")
def admin_queue_summary(db: Session = Depends(get_db), auth=Depends(current_session)):
    require_role(auth, "admin")
    return build_queue_summary(db)


@app.get("/api/audit")
def list_audit(limit: int = 100, offset: int = 0, db: Session = Depends(get_db), auth=Depends(current_session)):
    require_role(auth, "admin")
    limit = max(1, min(limit, 200))
    offset = max(0, offset)
    rows = db.execute(
        select(AuditEvent, User.username)
        .outerjoin(User, User.id == AuditEvent.user_id)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .offset(offset).limit(limit)
    ).all()
    return [{"id": event.id, "user_id": event.user_id, "username": username or "System", "action": event.action, "object_type": event.object_type, "object_id": event.object_id, "created_at": event.created_at.isoformat()} for event, username in rows]


@app.get("/api/integrations/graphspy/status")
async def graphspy_status(db: Session = Depends(get_db), auth=Depends(current_session)):
    user, _ = auth
    try:
        snapshot = await get_graphspy_connector().fetch_snapshot()
    except (ValueError, OSError):
        snapshot = None
    if snapshot is None:
        raise HTTPException(503, "GraphSpy connector configuration is invalid")
    audit(db, user.id, "integration.graphspy.status", "integration", "graphspy")
    db.commit()
    return {
        "connector": "graphspy",
        "state": snapshot.state,
        "checked_at": snapshot.checked_at.isoformat(),
        "message": snapshot.message,
    }
