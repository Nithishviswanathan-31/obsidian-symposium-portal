"""Participant team and invitation workflows against the Firestore Emulator."""

import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.collections import Collection
from app.db.firestore import get_firestore_client
from app.main import create_app
from app.models.events import EventCapability, EventDocument, EventStatus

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


def test_team_edit_leave_deactivate_and_search_states(team_context):
    http, client = team_context
    leader_email, leader_id = _create_user(http, "Team Manager")
    member_email, member_id = _create_user(http, "Current Member")
    other_email, other_id = _create_user(http, "Other Team Member")

    _login(http, leader_email)
    created = http.post("/api/v1/me/teams", json={"name": "  Event Crew  "})
    assert created.status_code == 201, created.text
    team_id = created.json()["id"]
    assert created.json()["name"] == "Event Crew"
    assert created.json()["members"][0]["college"] == "QA College"
    assert created.json()["members"][0]["department"] == "Computer Science"

    invitation = http.post(f"/api/v1/teams/{team_id}/invitations", json={"invitee_user_id": member_id})
    assert invitation.status_code == 201, invitation.text
    _login(http, member_email)
    assert http.post(f"/api/v1/team-invitations/{invitation.json()['id']}/accept").status_code == 200

    _login(http, other_email)
    other_team = http.post("/api/v1/me/teams", json={"name": "Other Crew"})
    assert other_team.status_code == 201, other_team.text

    _login(http, leader_email)
    updated = http.patch(f"/api/v1/me/teams/{team_id}", json={"name": "  Event Crew X  "})
    assert updated.status_code == 200 and updated.json()["name"] == "Event Crew X"
    assert http.patch(f"/api/v1/me/teams/{team_id}", json={"name": "   "}).status_code == 422

    search = http.get(f"/api/v1/me/team-participants?query=Current&team_id={team_id}")
    assert search.status_code == 200
    current_match = next(item for item in search.json() if item["participant_id"] == member_id)
    assert current_match["invite_state"] == "ALREADY_MEMBER"
    assert current_match["can_invite"] is False
    search_other = http.get("/api/v1/me/team-participants?query=Other")
    assert search_other.status_code == 200
    assert search_other.json()[0]["participant_id"] == other_id
    assert search_other.json()[0]["invite_state"] == "ANOTHER_ACTIVE_TEAM"
    assert search_other.json()[0]["can_invite"] is False

    _login(http, member_email)
    assert http.patch(f"/api/v1/me/teams/{team_id}", json={"name": "Unauthorized"}).status_code == 404
    assert http.delete(f"/api/v1/me/teams/{team_id}/leave").status_code == 204
    assert http.get("/api/v1/me/teams").json() == []
    assert http.post("/api/v1/me/teams", json={"name": "Member New Team"}).status_code == 201

    _login(http, leader_email)
    deactivated = http.delete(f"/api/v1/me/teams/{team_id}")
    assert deactivated.status_code == 200 and deactivated.json()["active"] is False
    assert http.get("/api/v1/me/teams").json() == []
    assert http.post("/api/v1/me/teams", json={"name": "Replacement Team"}).status_code == 201
    historical_member = client.collection("team_members").document(f"{team_id}:{leader_id}").get()
    assert historical_member.exists and historical_member.to_dict()["active"] is False


def test_active_team_selection_event_roster_and_team_pricing(team_context):
    http, client = team_context
    users = [_create_user(http, f"Roster Member {index}") for index in range(1, 5)]
    leader_email, leader_id = users[0]

    timestamp = datetime.now(UTC)
    for code, name, minimum, maximum in (
        ("TEAM-TWO", "Team Two Event", 2, 2),
        ("TEAM-FOUR", "Team Four Event", 2, 4),
    ):
        event = EventDocument(
            id=uuid4().hex,
            code=code,
            name=name,
            short_label=name,
            category_id="qa-category",
            capability=EventCapability.TEAM,
            min_team_size=minimum,
            max_team_size=maximum,
            fee_paise=15_000,
            registration_open=True,
            is_active=True,
            is_published=True,
            status=EventStatus.OPEN,
            created_at=timestamp,
            updated_at=timestamp,
        )
        client.collection(Collection.EVENTS.value).document(event.id).set(event.to_firestore())

    _login(http, leader_email)
    created = http.post("/api/v1/me/teams", json={"name": "Cyber Warriors"})
    assert created.status_code == 201, created.text
    team_id = created.json()["id"]

    for invitee_email, invitee_id in users[1:]:
        invitation = http.post(f"/api/v1/teams/{team_id}/invitations", json={"invitee_user_id": invitee_id})
        assert invitation.status_code == 201, invitation.text
        _login(http, invitee_email)
        accepted = http.post(f"/api/v1/team-invitations/{invitation.json()['id']}/accept")
        assert accepted.status_code == 200, accepted.text
        _login(http, leader_email)

    teams = http.get("/api/v1/me/teams")
    assert teams.status_code == 200, teams.text
    assert len(teams.json()) == 1
    assert teams.json()[0]["name"] == "Cyber Warriors"
    active_member_ids = [member["participant_id"] for member in teams.json()[0]["members"] if member["active"]]
    # Firestore document order is not join order; event rosters must include the leader.
    active_member_ids = [leader_id] + [member_id for member_id in active_member_ids if member_id != leader_id]
    assert set(active_member_ids) == {user_id for _, user_id in users}
    stored_member_ids = {
        item.to_dict()["participant_user_id"]
        for item in client.collection(Collection.TEAM_MEMBERS.value).where("team_id", "==", team_id).stream()
        if item.to_dict().get("active", True)
    }
    assert set(active_member_ids) == stored_member_ids

    invalid_size = http.post(
        "/api/v1/me/registrations",
        json={"selected_events": [{"event_code": "TEAM-TWO", "participation_type": "TEAM", "team_id": team_id, "roster_participant_ids": [leader_id]}]},
    )
    assert invalid_size.status_code == 422, invalid_size.text

    registered_two = http.post(
        "/api/v1/me/registrations",
        json={"selected_events": [{"event_code": "TEAM-TWO", "participation_type": "TEAM", "team_id": team_id, "roster_participant_ids": active_member_ids[:2]}]},
    )
    assert registered_two.status_code == 201, registered_two.text
    payload_two = registered_two.json()
    assert payload_two["payment"]["amount_paise"] == 30_000
    assert payload_two["participations"][0]["event_name"] == "Team Two Event"
    assert payload_two["participations"][0]["team_name"] == "Cyber Warriors"
    assert payload_two["participations"][0]["roster_count"] == 2

    registered_four = http.post(
        "/api/v1/me/registrations",
        json={"selected_events": [{"event_code": "TEAM-FOUR", "participation_type": "TEAM", "team_id": team_id, "roster_participant_ids": active_member_ids[:4]}]},
    )
    assert registered_four.status_code == 201, registered_four.text
    payload_four = registered_four.json()
    assert payload_four["payment"]["amount_paise"] == 60_000
    assert payload_four["participations"][0]["event_name"] == "Team Four Event"
    assert payload_four["participations"][0]["team_name"] == "Cyber Warriors"
    assert payload_four["participations"][0]["roster_count"] == 4
