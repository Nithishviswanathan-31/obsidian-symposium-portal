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
def on_spot_context():
    host = os.environ.get("OBSIDIAN_TEST_EMULATOR_HOST")
    project = os.environ.get("OBSIDIAN_TEST_PROJECT_ID")
    if not host or not project:
        pytest.skip("BLOCKED: explicit emulator host/test project absent; run scripts/test_emulator.ps1")
    settings = Settings(
        _env_file=None,
        app_env="test",
        firebase_project_id=project,
        firestore_emulator_host=host,
        jwt_signing_key="on-spot-test-" + "x" * 32,
        password_min_length=8,
    )
    client = get_firestore_client(settings)
    app = create_app(settings)
    auth = AuthService(client, settings)
    admin_email = f"admin-{uuid4().hex[:10]}@example.com"
    admin, _ = auth.register(email=admin_email, full_name="Desk Admin", password="admin-pass-123")
    client.collection(Collection.USERS.value).document(admin["id"]).update({"role": UserRole.ADMIN.value})
    with TestClient(app, base_url="https://testserver") as http:
        login = http.post("/api/v1/auth/login", json={"email": admin_email, "password": "admin-pass-123"})
        assert login.status_code == 200, login.text
        yield settings, client, http, auth


def test_admin_on_spot_registration_lifecycle_and_scope(on_spot_context):
    settings, client, http, auth = on_spot_context
    category = http.post("/api/v1/admin/event-categories", json={"name": f"On Spot {uuid4().hex[:8]}"})
    assert category.status_code == 201, category.text
    byte_knight_code = f"BYTE-KNIGHT-{uuid4().hex[:8].upper()}"
    event = http.post(
        "/api/v1/admin/events",
        json={
            "code": byte_knight_code,
            "name": "Byte & Knight",
            "short_label": "Chess",
            "category_id": category.json()["id"],
            "capability": "INDIVIDUAL",
            "fee_paise": 20000,
            "status": "OPEN",
            "is_active": True,
            "is_published": True,
            "registration_open": True,
        },
    )
    assert event.status_code == 201, event.text

    participant_email = f"desk-{uuid4().hex[:10]}@example.com"
    created = http.post(
        "/api/v1/admin/on-spot/participants",
        json={
            "email": participant_email,
            "full_name": "Desk Participant",
            "password": "participant-pass-123",
            "contact_phone": "7904243181",
        },
    )
    assert created.status_code == 201, created.text
    assert "password" not in created.text.lower()
    assert "password_hash" not in created.text.lower()
    participant_id = created.json()["user_id"]

    search = http.get("/api/v1/admin/on-spot/participants", params={"query": "7904243181"})
    assert search.status_code == 200
    assert search.json()[0]["user_id"] == participant_id

    registration = http.post(
        "/api/v1/admin/on-spot/registrations",
        json={
            "participant_id": participant_id,
            "selected_events": [{"event_code": byte_knight_code, "participation_type": "INDIVIDUAL", "team_id": None}],
            "payment_method": "MANUAL",
        },
    )
    assert registration.status_code == 201, registration.text
    body = registration.json()
    assert body["receipt"]["amount_paise"] == 20000
    assert body["receipt"]["payment_status"] == "PAID"
    assert body["registration"]["status"] == "CONFIRMED"
    assert body["registration"]["participations"][0]["participation_type"] == "INDIVIDUAL"
    assert body["receipt"]["event_names"] == ["Byte & Knight"]

    duplicate = http.post(
        "/api/v1/admin/on-spot/registrations",
        json={
            "participant_id": participant_id,
            "selected_events": [{"event_code": byte_knight_code, "participation_type": "INDIVIDUAL"}],
            "payment_method": "MANUAL",
        },
    )
    assert duplicate.status_code == 409

    registration_data = client.collection(Collection.REGISTRATIONS.value).document(body["registration"]["id"]).get().to_dict()
    assert registration_data["source"] == "ON_SPOT"
    actions = [snapshot.to_dict().get("action") for snapshot in client.collection(Collection.AUDIT_LOGS.value).stream()]
    assert "ON_SPOT_PARTICIPANT_CREATE" in actions
    assert "ON_SPOT_REGISTRATION_CREATE" in actions
    assert "ON_SPOT_PAYMENT_SETTLE" in actions

    team_category = http.post("/api/v1/admin/event-categories", json={"name": f"Team {uuid4().hex[:8]}"})
    assert team_category.status_code == 201
    team_event = http.post(
        "/api/v1/admin/events",
        json={
            "code": f"TEAM-{uuid4().hex[:8].upper()}",
            "name": "Team Desk Event",
            "short_label": "Team",
            "category_id": team_category.json()["id"],
            "capability": "TEAM",
            "min_team_size": 2,
            "max_team_size": 4,
            "fee_paise": 20000,
            "status": "OPEN",
            "is_active": True,
            "is_published": True,
            "registration_open": True,
        },
    )
    assert team_event.status_code == 201, team_event.text
    invalid_team = http.post(
        "/api/v1/admin/on-spot/registrations",
        json={
            "participant_id": participant_id,
            "selected_events": [{"event_code": team_event.json()["code"], "participation_type": "INDIVIDUAL"}],
            "payment_method": "MANUAL",
        },
    )
    assert invalid_team.status_code == 422

    participant_email_2 = f"participant-{uuid4().hex[:10]}@example.com"
    _, _ = auth.register(email=participant_email_2, full_name="Participant User", password="participant-pass-123")
    with TestClient(create_app(settings), base_url="https://testserver") as participant_http:
        assert participant_http.post("/api/v1/auth/login", json={"email": participant_email_2, "password": "participant-pass-123"}).status_code == 200
        assert participant_http.get("/api/v1/admin/on-spot/participants", params={"query": "Participant"}).status_code == 403

    judge_email = f"judge-{uuid4().hex[:10]}@example.com"
    judge, _ = auth.register(email=judge_email, full_name="Judge User", password="judge-pass-123")
    client.collection(Collection.USERS.value).document(judge["id"]).update({"role": UserRole.JUDGE.value})
    with TestClient(create_app(settings), base_url="https://testserver") as judge_http:
        assert judge_http.post("/api/v1/auth/login", json={"email": judge_email, "password": "judge-pass-123"}).status_code == 200
        assert judge_http.get("/api/v1/admin/on-spot/participants", params={"query": "Participant"}).status_code == 403
