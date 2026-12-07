import os

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_nexus.db")
os.environ.setdefault("BOOTSTRAP_TOKEN", "")
os.environ.setdefault("COOKIE_SECURE", "false")

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "nexus-api"}

def test_jobs_require_authentication():
    response = client.get("/api/jobs")
    assert response.status_code == 401

def test_bootstrap_is_disabled_without_secret():
    response = client.post("/api/auth/bootstrap", json={"username":"administrator","password":"a-long-password-for-testing-123"})
    assert response.status_code == 403
