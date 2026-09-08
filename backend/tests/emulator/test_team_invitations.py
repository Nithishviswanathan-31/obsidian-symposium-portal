"""Participant team and invitation workflows against the Firestore Emulator."""

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.firestore import get_firestore_client
from app.main import create_app

pytestmark = pytest.mark.emulator


def _profile_payload(email: str, name: str) -> dict[str, object]:
    return {
        "email": email,
        "full_name": name,
        "password": "strong-pass-123",
        "contact_phone": "9000000000",
        "college": "QA College",
        "department": "Computer Science",
        "course": "B.Tech",
        "student_id": f"STU-{uuid4().hex[:8]}",
        "year_of_study": 2,
        "semester": 3,
    }


@pytest.fixture()
def team_context():
    host = os.environ.get("OBSIDIAN_TEST_EMULATOR_HOST")
    project = os.environ.get("OBSIDIAN_TEST_PROJECT_ID")
    if not host or not project:
        pytest.skip("BLOCKED: explicit emulator host/test project absent; run scripts/test_emulator.ps1")
    settings = Settings(
        _env_file=None,
        app_env="test",
        firebase_project_id=project,
        firestore_emulator_host=host,
        jwt_signing_key="team-test-" + "x" * 32,
        password_min_length=8,
    )
    client = get_firestore_client(settings)
    with TestClient(create_app(settings), base_url="https://testserver") as http:
        yield http, client


def _create_user(http: TestClient, name: str) -> tuple[str, str]:
    email = f"{uuid4().hex[:12]}@example.com"
    response = http.post("/api/v1/auth/register", json=_profile_payload(email, name))
    assert response.status_code == 201, response.text
    return email, response.json()["user"]["id"]


def _login(http: TestClient, email: str) -> None:
    http.cookies.clear()
    response = http.post("/api/v1/auth/login", json={"email": email, "password": "strong-pass-123"})
    assert response.status_code == 200, response.text


def test_team_invitation_lifecycle_and_authorization(team_context):
    http, _ = team_context
    leader_email, leader_id = _create_user(http, "Team Leader")
    invitee_email, invitee_id = _create_user(http, "Invited Member")
    rejected_email, rejected_id = _create_user(http, "Rejected Member")
    outsider_email, outsider_id = _create_user(http, "Outsider")

    _login(http, leader_email)
    created = http.post("/api/v1/me/teams", json={"name": "QA Team"})
    assert created.status_code == 201, created.text
    team = created.json()
    assert team["is_owner"] is True and team["owner_name"] == "Team Leader"
    assert len(team["members"]) == 1 and team["members"][0]["participant_id"] == leader_id

    found = http.get("/api/v1/me/team-participants?query=Invited")
    assert found.status_code == 200 and found.json()[0]["participant_id"] == invitee_id
    invitation = http.post(f"/api/v1/teams/{team['id']}/invitations", json={"invitee_user_id": invitee_id})
    assert invitation.status_code == 201, invitation.text
    invitation_id = invitation.json()["id"]
    assert http.post(f"/api/v1/teams/{team['id']}/invitations", json={"invitee_user_id": invitee_id}).status_code == 409

    rejected_invitation = http.post(f"/api/v1/teams/{team['id']}/invitations", json={"invitee_user_id": rejected_id})
    assert rejected_invitation.status_code == 201, rejected_invitation.text

    _login(http, outsider_email)
    assert http.post(f"/api/v1/teams/{team['id']}/invitations", json={"invitee_user_id": outsider_id}).status_code == 404
    assert http.post(f"/api/v1/team-invitations/{invitation_id}/accept").status_code == 404

    _login(http, invitee_email)
    pending = http.get("/api/v1/team-invitations")
    assert pending.status_code == 200 and len(pending.json()) == 1
    assert pending.json()[0]["team_name"] == "QA Team"
    assert http.post(f"/api/v1/team-invitations/{invitation_id}/accept").status_code == 200
    teams = http.get("/api/v1/me/teams")
    assert teams.status_code == 200 and len(teams.json()) == 1
    assert len(teams.json()[0]["members"]) == 2
    assert http.post("/api/v1/me/teams", json={"name": "Second Team"}).status_code == 409

    _login(http, rejected_email)
    rejected_pending = http.get("/api/v1/team-invitations")
    assert rejected_pending.status_code == 200 and len(rejected_pending.json()) == 1
    rejected_id = rejected_pending.json()[0]["id"]
    assert http.post(f"/api/v1/team-invitations/{rejected_id}/reject").status_code == 200
    assert http.get("/api/v1/team-invitations").json() == []
