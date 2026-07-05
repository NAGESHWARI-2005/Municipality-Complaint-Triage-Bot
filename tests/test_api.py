"""
End-to-end API tests (Week 3 testing plan: full bot flow, admin access control).
Uses a temporary SQLite DB so it never touches your real data/complaints.db.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ["DATABASE_URL"] = "sqlite:///./test_complaints.db"

from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def test_health_check():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_triage_preview_endpoint():
    resp = client.post("/complaints/triage", json={
        "citizen_name": "Test User",
        "complaint_text": "There is a large pothole on the main road near the school.",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["category"] in ("road_damage", "other")
    assert body["priority"] in ("Low", "Medium", "High", "Critical")
    assert "department" in body


def test_submit_complaint_creates_ticket():
    resp = client.post("/complaints/submit", json={
        "citizen_name": "Jane Doe",
        "complaint_text": "Streetlight outside my house has not worked for 2 weeks.",
    })
    assert resp.status_code == 200
    ticket = resp.json()
    assert ticket["id"] > 0
    assert ticket["status"] == "Open"


def test_admin_endpoints_require_token():
    resp = client.post("/kb/refresh")
    assert resp.status_code == 401

    resp = client.post("/kb/refresh", headers={"x-admin-token": "wrong-token"})
    assert resp.status_code == 401


def test_kb_preview_no_token_needed():
    resp = client.get("/kb/preview")
    assert resp.status_code == 200
    assert "documents" in resp.json()


def teardown_module(module):
    # Clean up the test DB file after the test session
    test_db = Path("./test_complaints.db")
    if test_db.exists():
        test_db.unlink()
