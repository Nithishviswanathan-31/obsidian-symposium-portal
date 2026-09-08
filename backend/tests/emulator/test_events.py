"""Phase 3 Firestore-backed event API tests."""
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.collections import Collection
from app.db.firestore import get_firestore_client
from app.main import create_app
from app.models.auth import UserRole
from app.services.auth import AuthService

pytestmark = pytest.mark.emulator

@pytest.fixture(scope="module")
def event_context():
    host, project = os.environ.get("OBSIDIAN_TEST_EMULATOR_HOST"), os.environ.get("OBSIDIAN_TEST_PROJECT_ID")
    if not host or not project: pytest.skip("BLOCKED: explicit emulator host/test project absent; run scripts/test_emulator.ps1")
    settings=Settings(_env_file=None,app_env="test",firebase_project_id=project,firestore_emulator_host=host,jwt_signing_key="event-test-"+"x"*32,password_min_length=8)
    client=get_firestore_client(settings); app=create_app(settings); auth=AuthService(client,settings)
    user, _ = auth.register(email="admin@example.com",full_name="Admin",password="strong-pass-123")
    client.collection(Collection.USERS.value).document(user["id"]).update({"role":UserRole.ADMIN.value})
    with TestClient(app, base_url="https://testserver") as http:
        http.post("/api/v1/auth/login",json={"email":"admin@example.com","password":"strong-pass-123"})
        yield client,http

def test_admin_event_visibility_and_pricing(event_context):
    client,http=event_context
    cat=http.post("/api/v1/admin/event-categories",json={"name":"Programming"}); assert cat.status_code==201
    event={"code":"BYTE-KNIGHT","name":"Byte & Knight","short_label":"Byte","category_id":cat.json()["id"],"capability":"INDIVIDUAL","fee_paise":20000,"status":"OPEN","is_active":True,"is_published":True,"registration_open":True}
    created=http.post("/api/v1/admin/events",json=event); assert created.status_code==201,created.text
    assert http.get("/api/v1/public/events").status_code==200
    assert http.get("/api/v1/public/events/byte-knight").json()["code"]=="BYTE-KNIGHT"

def test_admin_venue_schedule_lifecycle_and_public_visibility(event_context):
    _, http = event_context
    events = http.get("/api/v1/admin/events").json()
    event = events[0]
    suffix = uuid4().hex[:8]
    created = http.post("/api/v1/admin/venues", json={"name": f"QA Venue {suffix}", "description": "Emulator-only venue", "capacity": 120, "is_active": True})
    assert created.status_code == 201, created.text
    venue = created.json()
    renamed = http.put(f"/api/v1/admin/venues/{venue['id']}", json={"name": f"QA Venue Updated {suffix}", "description": "Updated emulator venue", "capacity": 140, "is_active": True})
    assert renamed.status_code == 200, renamed.text
    schedule_payload = {"event_id": event["id"], "venue_id": venue["id"], "event_date": "2030-01-10", "start_time": "10:00:00", "end_time": "11:00:00", "room_or_hall": "Seminar Hall 1", "is_published": False}
    schedule = http.post("/api/v1/admin/schedules", json=schedule_payload)
    assert schedule.status_code == 201, schedule.text
    schedule_id = schedule.json()["id"]
    published = http.put(f"/api/v1/admin/schedules/{schedule_id}", json={**schedule_payload, "is_published": True})
    assert published.status_code == 200, published.text
    assert published.json()["room_or_hall"] == "Seminar Hall 1"
    public = http.get("/api/v1/public/schedule")
    assert public.status_code == 200, public.text
    visible = next(item for item in public.json() if item["id"] == schedule_id)
    assert visible["venue_name"] == f"QA Venue Updated {suffix}"
    assert visible["event_date"] == "2030-01-10"
    assert http.post("/api/v1/admin/schedules", json={**schedule_payload, "start_time": "12:00:00", "end_time": "11:00:00"}).status_code == 422
    assert http.get("/api/v1/admin/venues").status_code == 200
    http.post("/api/v1/auth/logout")
    public_without_admin = http.get("/api/v1/public/schedule")
    assert public_without_admin.status_code == 200, public_without_admin.text
    assert any(item["id"] == schedule_id for item in public_without_admin.json())

def test_non_admin_cannot_manage_events(event_context):
    _,http=event_context
    http.post("/api/v1/auth/logout")
    assert http.get("/api/v1/admin/events").status_code==401
