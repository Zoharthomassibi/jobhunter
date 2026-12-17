import os
os.environ["SMTP_EMAIL"] = "test@example.com"
os.environ["SMTP_PASSWORD"] = "test"

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_jobs_empty_initially():
    r = client.get("/jobs")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_apply_without_resume_fails():
    r = client.post("/apply", json={"job_ids": [0]})
    assert r.status_code == 400


def test_root_html_loads():
    r = client.get("/")
    assert r.status_code == 200
    assert "Job Hunter" in r.text
