"""Real Firestore coverage for atomic desk registration and shared registration rules."""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore_v1 import Client
from pydantic import ValidationError

from app.api.auth import get_authenticated_user
from app.core.config import Settings
from app.db.firestore import get_firestore_client
from app.main import create_app
from app.models.auth import ParticipantDocument, UserDocument
from app.models.events import EventDocument
from app.schemas.admin import OnSpotRegistrationInput
from app.schemas.registration import SelectedEventInput
from app.services.auth import AuthService, claim_id
from app.services.on_spot import (
    OnSpotConflict,
    OnSpotNotFound,
    OnSpotService,
    OnSpotValidation,
)
from app.services.payments import PaymentService, TestPaymentProvider
from app.services.registrations import RegistrationService, RegistrationValidation

pytestmark = pytest.mark.emulator


@pytest.fixture(scope="module")
def desk():
    project, host = os.getenv("OBSIDIAN_TEST_PROJECT_ID"), os.getenv("OBSIDIAN_TEST_EMULATOR_HOST")
    if not project or not host:
        pytest.skip("Run scripts/test_emulator.ps1 with an isolated emulator")
    settings = Settings(_env_file=None, app_env="test", firebase_project_id=project,
                        firestore_emulator_host=host, jwt_signing_key="desk-tests-" + "x" * 32,
                        password_min_length=8)
    get_firestore_client(settings)  # Enforce the application's explicit emulator safety guard.
    # Keep new fixtures out of legacy search tests that intentionally scan only 100 records.
    client = Client(project=project, credentials=AnonymousCredentials(), database="on-spot-tests")
    registrations = RegistrationService(client)
    service = OnSpotService(client, AuthService(client, settings), registrations,
                            PaymentService(client, settings, TestPaymentProvider()))
    actor = seed_person(client, role="ADMIN")
    return SimpleNamespace(client=client, settings=settings, registrations=registrations, service=service, actor=actor)


def seed_person(client, role="PARTICIPANT", college="College A"):
    uid, stamp = uuid4().hex, datetime.now(UTC)
    email = f"{uid}@example.com"
    user = UserDocument(id=uid, email=email, normalized_email=email, full_name=f"Student {uid[:6]}",
                        password_hash="fixture-unusable-password-hash", role=role, created_at=stamp, updated_at=stamp)
    profile = ParticipantDocument(id=uid, user_id=uid, college=college, created_at=stamp, updated_at=stamp)
    batch = client.batch()
    batch.create(client.collection("users").document(uid), user.to_firestore())
    batch.create(client.collection("participants").document(uid), profile.to_firestore())
    batch.create(client.collection("unique_claims").document(claim_id("user-email", email)),
                 {"namespace": "user-email", "normalized_value": email, "target_id": uid})
    batch.commit()
    return uid


def event(desk, minimum=2, maximum=3, kind="TEAM", fee=23700):
    eid, stamp = uuid4().hex, datetime.now(UTC)
    value = EventDocument(id=eid, code=f"DESK-{eid}", name="Desk Robotics", short_label="Robotics",
                          category_id="test", capability=kind, min_team_size=minimum if kind == "TEAM" else None,
                          max_team_size=maximum if kind == "TEAM" else None, fee_paise=fee,
                          status="OPEN", is_active=True, is_published=True, registration_open=True,
                          created_at=stamp, updated_at=stamp)
    desk.client.collection("events").document(eid).create(value.to_firestore())
    return value


def payload(desk, *, count=2, new_count=0, selected_count=None, selected_event=None, ids=None):
    selected_event = selected_event or event(desk)
    ids = ids if ids is not None else [seed_person(desk.client, college=f"College {i}") for i in range(count-new_count)]
    members = [{"key": f"existing-{i}", "participant_id": uid} for i, uid in enumerate(ids)]
    members += [{"key": f"new-{i}", "new_participant": {"full_name": f"New Student {i}",
                 "email": f"draft-{uuid4().hex}@example.com", "password": "new-password-123", "college": "Different College"}}
                for i in range(new_count)]
    return {"selected_events": [{"event_code": selected_event.code, "participation_type": "TEAM"}],
            "payment_method": "MANUAL", "new_team": {"name": "  Tech Titans  ", "members": members,
            "leader_key": members[0]["key"], "roster_keys": [m["key"] for m in members[:selected_count]]}}


def submit(desk, body, quote=False):
    return desk.service.submit(OnSpotRegistrationInput.model_validate(body), desk.actor, quote=quote)


def counts(desk):
    return {name: len(list(desk.client.collection(name).stream())) for name in (
        "users", "participants", "unique_claims", "teams", "team_members", "team_membership_claims",
        "registrations", "event_participations", "registration_claims", "payment_obligations", "payment_orders", "audit_logs", "auth_sessions")}


@pytest.mark.parametrize("count,new_count", [(2, 0), (2, 2), (3, 1)])
def test_new_team_existing_new_and_mixed(desk, count, new_count):
    body = payload(desk, count=count, new_count=new_count)
    before = counts(desk)
    quote = submit(desk, body, quote=True)
    assert quote["amount_paise"] == count * 23700
    assert counts(desk) == before
    body["quoted_amount_paise"] = quote["amount_paise"]
    result = submit(desk, body)
    registration = result.registration
    assert registration.status == "CONFIRMED" and result.receipt.payment_status == "PAID"
    assert result.receipt.amount_paise == count * 23700
    assert result.receipt.team_names == ["Tech Titans"]
    assert result.receipt.source == "ON_SPOT" and result.receipt.payment_method == "MANUAL"
    part = registration.participations[0]
    assert len(part.roster_snapshot) == count and len(part.roster_names) == count
    team = desk.registrations.teams.get_by_id(part.team_id)
    assert team.owner_user_id == registration.participant_user_id
    assert team.owner_user_id in part.roster_snapshot
    assert len(desk.registrations.team_members(team.id)) == count
    stored = desk.registrations.registrations.get_by_id(registration.id)
    assert stored.source == "ON_SPOT"
    order = desk.client.collection("payment_orders").document(f"onspot:{registration.payment.id}").get().to_dict()
    assert order["provider"] == "ON_SPOT" and order["status"] == "PAID"
    after = counts(desk)
    assert after["users"] - before["users"] == new_count
    assert after["auth_sessions"] == before["auth_sessions"]
    audit = next(row.to_dict() for row in desk.client.collection("audit_logs").stream()
                 if row.to_dict().get("entity_id") == registration.id)
    assert audit["actor_user_id"] == desk.actor
    assert audit["metadata"]["participant_ids"] == part.roster_snapshot


def test_explicit_subset_new_and_existing_team(desk):
    body = payload(desk, count=5, selected_count=2)
    result = submit(desk, body)
    part = result.registration.participations[0]
    team = desk.registrations.teams.get_by_id(part.team_id)
    assert len(desk.registrations.team_members(team.id)) == 5
    assert len(part.roster_snapshot) == 2
    next_event = event(desk)
    ids = [m["participant_id"] for m in body["new_team"]["members"]]
    existing = {"participant_id": team.owner_user_id, "selected_events": [{"event_code": next_event.code,
                "participation_type": "TEAM", "team_id": team.id, "roster_participant_ids": [ids[0], ids[3], ids[4]]}]}
    result = submit(desk, existing)
    assert result.registration.participations[0].roster_snapshot == [ids[0], ids[3], ids[4]]
    assert result.receipt.amount_paise == 3 * next_event.fee_paise
    assert desk.service.participant_teams(ids[1]) == ()
    assert team.id in [item.id for item in desk.service.participant_teams(ids[0])]
    existing["participant_id"] = ids[1]
    with pytest.raises(OnSpotValidation, match="leader"):
        submit(desk, existing)


@pytest.mark.parametrize("count,match", [(1, "at least 2"), (4, "maximum of 3")])
def test_invalid_sizes_rollback(desk, count, match):
    body = payload(desk, count=count, new_count=1)
    before = counts(desk)
    with pytest.raises(OnSpotValidation, match=match):
        submit(desk, body)
    assert counts(desk) == before


@pytest.mark.parametrize("mutation,exception", [
    ("duplicate_id", OnSpotConflict), ("duplicate_email", OnSpotConflict),
    ("duplicate_key", ValidationError), ("duplicate_roster", ValidationError),
    ("missing_leader", ValidationError), ("blank_name", ValidationError), ("long_name", ValidationError),
    ("invalid_event", OnSpotValidation), ("individual_event", OnSpotValidation),
    ("individual_type", ValidationError), ("inactive_participant", OnSpotValidation),
    ("invalid_participant", OnSpotValidation), ("existing_email", OnSpotConflict),
])
def test_invalid_drafts_do_not_write(desk, mutation, exception):
    body = payload(desk, count=2, new_count=1)
    draft = body["new_team"]
    if mutation == "duplicate_id": draft["members"][1] = {"key": "new-0", "participant_id": draft["members"][0]["participant_id"]}
    if mutation == "duplicate_email":
        draft["members"][0] = {"key": "existing-0", "new_participant": dict(draft["members"][1]["new_participant"])}
    if mutation == "duplicate_key": draft["members"][1]["key"] = draft["members"][0]["key"]
    if mutation == "duplicate_roster": draft["roster_keys"] *= 2
    if mutation == "missing_leader": draft["leader_key"] = "missing"
    if mutation == "blank_name": draft["name"] = "   "
    if mutation == "long_name": draft["name"] = "x" * 121
    if mutation == "invalid_event": body["selected_events"][0]["event_code"] = "MISSING"
    if mutation == "individual_event": body["selected_events"][0]["event_code"] = event(desk, kind="INDIVIDUAL").code
    if mutation == "individual_type": body["selected_events"][0]["participation_type"] = "INDIVIDUAL"
    if mutation == "inactive_participant": desk.client.collection("participants").document(draft["members"][0]["participant_id"]).update({"is_active": False})
    if mutation == "invalid_participant": draft["members"][0]["participant_id"] = "missing"
    if mutation == "existing_email": draft["members"][1]["new_participant"]["email"] = draft["members"][0]["participant_id"] + "@example.com"
    before = counts(desk)
    with pytest.raises(exception): submit(desk, body)
    assert counts(desk) == before


def test_duplicate_names_allowed_and_membership_conflict(desk):
    first = payload(desk)
    submit(desk, first)
    submit(desk, payload(desk))  # Same name is intentionally valid.
    before = counts(desk)
    with pytest.raises(OnSpotConflict, match="another team"):
        submit(desk, first)
    assert counts(desk) == before


def test_registration_conflict_and_invalid_team(desk):
    body = payload(desk)
    result = submit(desk, body)
    part = result.registration.participations[0]
    existing = {"participant_id": result.participant.user_id, "selected_events": [{
        **body["selected_events"][0], "team_id": part.team_id, "roster_participant_ids": part.roster_snapshot}]}
    with pytest.raises(OnSpotConflict, match="already registered"): submit(desk, existing)
    for team_id in ["missing", "invalid/path"]:
        existing["selected_events"][0]["team_id"] = team_id
        with pytest.raises(OnSpotNotFound): submit(desk, existing)


def test_fee_change_requires_review_and_normal_registration_reads_current_fee(desk):
    value = event(desk)
    body = payload(desk, selected_event=value)
    quote = submit(desk, body, quote=True)
    desk.client.collection("events").document(value.id).update({"fee_paise": 32100})
    body["quoted_amount_paise"] = quote["amount_paise"]
    before = counts(desk)
    with pytest.raises(OnSpotConflict, match="fee has changed"): submit(desk, body)
    assert counts(desk) == before
    body.pop("quoted_amount_paise")
    assert submit(desk, body).receipt.amount_paise == 64200
    single = event(desk, kind="INDIVIDUAL")
    uid = seed_person(desk.client)
    selection = [SelectedEventInput(event_code=single.code, participation_type="INDIVIDUAL")]
    desk.registrations.create_registration(uid, selection, quote=True)
    desk.client.collection("events").document(single.id).update({"fee_paise": 45600})
    reg = desk.registrations.create_registration(uid, selection)
    assert desk.registrations.payments.get_by_id(reg.payment_obligation_id).amount_paise == 45600


def test_failure_after_staging_all_writes_rolls_back(desk, monkeypatch):
    body = payload(desk, new_count=1)
    original = desk.registrations.write_registration
    def fail(*args):
        original(*args)
        raise RegistrationValidation("Injected transaction failure")
    monkeypatch.setattr(desk.registrations, "write_registration", fail)
    before = counts(desk)
    with pytest.raises(OnSpotValidation, match="Injected"):
        submit(desk, body)
    assert counts(desk) == before


def test_concurrent_membership_claim(desk):
    shared = seed_person(desk.client)
    bodies = [payload(desk, ids=[seed_person(desk.client), shared]) for _ in range(2)]
    def attempt(body):
        try:
            return submit(desk, body)
        except OnSpotConflict:
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, bodies))
    assert sum(result is not None for result in results) == 1
    memberships = [row.to_dict() for row in desk.client.collection("team_members").where("participant_user_id", "==", shared).stream()]
    assert len([row for row in memberships if row["active"]]) == 1


def test_http_permissions_error_mapping_and_individual(desk):
    app = create_app(desk.settings)
    app.state.on_spot_service = desk.service
    body = payload(desk)
    with TestClient(app) as http:
        for suffix in ["", "/quote"]:
            assert http.post("/api/v1/admin/on-spot/registrations" + suffix, json=body).status_code == 401
        for role in ["PARTICIPANT", "JUDGE"]:
            app.dependency_overrides[get_authenticated_user] = lambda role=role: SimpleNamespace(user=SimpleNamespace(id=desk.actor, role=role))
            assert http.post("/api/v1/admin/on-spot/registrations", json=body).status_code == 403
        app.dependency_overrides[get_authenticated_user] = lambda: SimpleNamespace(user=SimpleNamespace(id=desk.actor, role="ADMIN"))
        assert http.post("/api/v1/admin/on-spot/registrations/quote", json=body).status_code == 200
        assert http.post("/api/v1/admin/on-spot/registrations", json={**body, "amount_paise": 1}).status_code == 422
        uid, individual = seed_person(desk.client), event(desk, kind="INDIVIDUAL")
        simple = {"participant_id": uid, "selected_events": [{"event_code": individual.code, "participation_type": "INDIVIDUAL"}]}
        response = http.post("/api/v1/admin/on-spot/registrations", json=simple)
        assert response.status_code == 201, response.text
        assert response.json()["receipt"]["payment_status"] == "PAID"
        simple["selected_events"] = [{"event_code": event(desk).code, "participation_type": "TEAM", "team_id": "missing"}]
        assert http.post("/api/v1/admin/on-spot/registrations", json=simple).status_code == 404
        simple["selected_events"][0]["participation_type"] = "INDIVIDUAL"
        assert http.post("/api/v1/admin/on-spot/registrations", json=simple).status_code == 422



def test_final_amount_ignores_stale_pretransaction_event_lookup(desk, monkeypatch):
    value = event(desk, fee=15000)
    body = payload(desk, selected_event=value)
    # Simulate a stale repository lookup while Firestore has a newer fee.
    monkeypatch.setattr(desk.registrations.events, "get_one_by_field", lambda *args: value)
    desk.client.collection("events").document(value.id).update({"fee_paise": 38900})
    result = submit(desk, body)
    assert result.receipt.amount_paise == 77800


def test_transaction_transport_errors_are_sanitized(desk, monkeypatch):
    from google.api_core.exceptions import Aborted, ServiceUnavailable

    from app.services import on_spot
    from app.services.on_spot import OnSpotUnavailable
    body = payload(desk)
    before = counts(desk)
    def unavailable(*args):
        raise ServiceUnavailable("private database transport detail")
    monkeypatch.setattr(on_spot, "run_transaction", unavailable)
    with pytest.raises(OnSpotUnavailable) as error:
        submit(desk, body)
    assert "private database" not in str(error.value)
    def exhausted(*args):
        raise ValueError("Failed to commit transaction in 10 attempts") from Aborted("private contention detail")
    monkeypatch.setattr(on_spot, "run_transaction", exhausted)
    with pytest.raises(OnSpotUnavailable) as error:
        submit(desk, body)
    assert "private contention" not in str(error.value)
    assert counts(desk) == before


def test_receipt_failure_reports_confirmed_registration(desk, monkeypatch):
    from google.api_core.exceptions import ServiceUnavailable

    from app.services.on_spot import OnSpotUnavailable
    body = payload(desk)
    def fail(*args):
        raise ServiceUnavailable("private receipt read error")
    monkeypatch.setattr(desk.service, "participant_response", fail)
    before = counts(desk)
    with pytest.raises(OnSpotUnavailable, match="was confirmed"):
        submit(desk, body)
    assert counts(desk)["registrations"] == before["registrations"] + 1
