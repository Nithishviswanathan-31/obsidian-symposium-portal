"""End-to-end authentication tests against the real Firestore Emulator."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.collections import Collection, SupportingCollection
from app.db.firestore import get_firestore_client
from app.main import create_app
from app.models.auth import UserRole
from app.services.auth import AuthService, claim_id

pytestmark = pytest.mark.emulator


@pytest.fixture(scope="module")
def auth_context():
    host = os.environ.get("OBSIDIAN_TEST_EMULATOR_HOST")
    project = os.environ.get("OBSIDIAN_TEST_PROJECT_ID")
    if not host or not project:
        pytest.skip("BLOCKED: explicit emulator host/test project absent; run scripts/test_emulator.ps1")
    settings = Settings(
        _env_file=None, app_env="test", firebase_project_id=project,
        firestore_emulator_host=host, jwt_signing_key="test-secret-" + "x" * 32,
        password_min_length=8,
    )
    client = get_firestore_client(settings)
    app = create_app(settings)
    with TestClient(app, base_url="https://testserver") as http:
        yield settings, client, app, http


def unique_email():
    return f"user-{uuid4().hex[:12]}@example.com"


def registration_payload(email, full_name, password):
    return {
        "email": email, "full_name": full_name, "password": password,
        "contact_phone": "9000000000", "college": "QA College", "department": "Computer Science",
        "course": "B.Tech", "student_id": f"STU-{uuid4().hex[:8]}", "year_of_study": 2, "semester": 3,
    }


def test_registration_creates_user_and_participant_atomically(auth_context):
    settings, client, _, http = auth_context
    email = unique_email()
    response = http.post("/api/v1/auth/register", json=registration_payload(email, "Ada Lovelace", "strong-pass-123"))
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["user"]["role"] == "PARTICIPANT"
    assert "password" not in response.text and "hash" not in response.text.lower()
    user_id = body["user"]["id"]
    user = client.collection(Collection.USERS.value).document(user_id).get().to_dict()
    participant = client.collection(Collection.PARTICIPANTS.value).document(user_id).get().to_dict()
    assert user["normalized_email"] == email
    assert user["password_hash"].startswith("$argon2id$")
    assert "password" not in user and participant["user_id"] == user_id
    assert http.get("/api/v1/auth/me").status_code == 200


def test_registration_requires_and_updates_participant_profile(auth_context):
    _, client, _, http = auth_context
    email = unique_email()
    assert http.post("/api/v1/auth/register", json={"email": email, "full_name": "Incomplete", "password": "strong-pass-123"}).status_code == 422
    response = http.post("/api/v1/auth/register", json=registration_payload(email, "Profile User", "strong-pass-123"))
    assert response.status_code == 201, response.text
    user_id = response.json()["user"]["id"]
    stored = client.collection(Collection.PARTICIPANTS.value).document(user_id).get().to_dict()
    assert stored["student_id"].startswith("STU-") and stored["semester"] == 3
    updated = http.patch("/api/v1/auth/participant", json={
        "contact_phone": "9111111111", "whatsapp_number": "9222222222", "college": "Updated College",
        "department": "IT", "course": "BCA", "student_id": "REG-2", "year_of_study": 3, "semester": 5,
    })
    assert updated.status_code == 200, updated.text
    assert updated.json()["college"] == "Updated College" and updated.json()["semester"] == 5


def test_duplicate_and_concurrent_email_registration(auth_context):
    _, client, _, http = auth_context
    email = unique_email()
    payload = registration_payload(email, "Concurrent User", "strong-pass-123")
    assert http.post("/api/v1/auth/register", json=payload).status_code == 201
    assert http.post("/api/v1/auth/register", json=payload).status_code == 409

    concurrent_email = unique_email()
    def attempt(_):
        with TestClient(create_app(auth_context[0]), base_url="https://testserver") as local:
            return local.post("/api/v1/auth/register", json={**payload, "email": concurrent_email}).status_code
    with ThreadPoolExecutor(max_workers=6) as pool:
        statuses = list(pool.map(attempt, range(6)))
    assert statuses.count(201) == 1, statuses
    assert statuses.count(409) == 5
    claim = client.collection(SupportingCollection.UNIQUE_CLAIMS.value).document(claim_id("user-email", concurrent_email)).get()
    assert claim.exists


def test_login_wrong_password_inactive_and_me(auth_context):
    _, client, _, http = auth_context
    email = unique_email()
    assert http.post("/api/v1/auth/register", json=registration_payload(email, "Login User", "strong-pass-123")).status_code == 201
    http.cookies.clear()
    assert http.post("/api/v1/auth/login", json={"email": email, "password": "wrong-pass"}).status_code == 401
    claim = client.collection(SupportingCollection.UNIQUE_CLAIMS.value).document(claim_id("user-email", email)).get().to_dict()
    user_ref = client.collection(Collection.USERS.value).document(claim["target_id"])
    user_ref.update({"is_active": False})
    assert http.post("/api/v1/auth/login", json={"email": email, "password": "strong-pass-123"}).status_code == 401
    user_ref.update({"is_active": True})
    login = http.post("/api/v1/auth/login", json={"email": email, "password": "strong-pass-123"})
    assert login.status_code == 200
    login_cookie = login.headers["set-cookie"].lower()
    assert "httponly" in login_cookie
    assert "secure" in login_cookie
    assert "samesite=none" in login_cookie
    assert "path=/" in login_cookie
    assert http.get("/api/v1/auth/me").json()["user"]["email"] == email
    profile = http.get("/api/v1/auth/participant")
    assert profile.status_code == 200
    assert profile.json()["is_active"] is True


def test_logout_revokes_session_and_me_requires_auth(auth_context):
    _, _, _, http = auth_context
    email = unique_email()
    http.post("/api/v1/auth/register", json=registration_payload(email, "Logout User", "strong-pass-123"))
    logout = http.post("/api/v1/auth/logout")
    assert logout.status_code == 200
    logout_cookie = logout.headers["set-cookie"].lower()
    assert "httponly" in logout_cookie
    assert "secure" in logout_cookie
    assert "samesite=none" in logout_cookie
    assert "path=/" in logout_cookie
    assert http.get("/api/v1/auth/me").status_code == 401
    assert http.post("/api/v1/auth/logout").status_code == 401


def test_jwt_validation_rejects_malformed_issuer_audience_and_algorithm(auth_context):
    settings, _, _, http = auth_context
    email = unique_email()
    http.post("/api/v1/auth/register", json=registration_payload(email, "JWT User", "strong-pass-123"))
    token = http.cookies.get("obsidian_access")
    assert token
    for claims in ({"iss": "wrong"}, {"aud": "wrong"}):
        decoded = jwt.decode(token, settings.jwt_signing_key, algorithms=["HS256"], options={"verify_signature": False})
        decoded.update(claims)
        bad = jwt.encode(decoded, settings.jwt_signing_key, algorithm="HS256")
        assert http.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {bad}"}).status_code == 401
    decoded = jwt.decode(token, options={"verify_signature": False}, algorithms=["HS256"])
    alg_none = jwt.encode(decoded, key="", algorithm="none")
    assert http.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {alg_none}"}).status_code == 401
    assert http.get("/api/v1/auth/me", headers={"Authorization": "Bearer malformed"}).status_code == 401


def test_password_reset_is_generic_single_use_and_revokes_old_session(auth_context):
    settings, client, app, http = auth_context
    email = unique_email()
    http.post("/api/v1/auth/register", json=registration_payload(email, "Reset User", "strong-pass-123"))
    old_token = http.cookies.get("obsidian_access")
    assert http.post("/api/v1/auth/password-reset/request", json={"email": "missing@example.com"}).status_code == 200
    assert http.post("/api/v1/auth/password-reset/request", json={"email": email}).json()["message"].startswith("If the account exists")
    raw = app.state.auth_service.test_reset_token(email)
    assert raw and "token" not in http.post("/api/v1/auth/password-reset/request", json={"email": email}).text.lower()
    reset = http.post("/api/v1/auth/password-reset/confirm", json={"token": raw, "new_password": "new-strong-pass-123"})
    assert reset.status_code == 200
    assert http.post("/api/v1/auth/password-reset/confirm", json={"token": raw, "new_password": "another-pass-123"}).status_code == 400
    assert http.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 401
    http.cookies.clear()
    assert http.post("/api/v1/auth/login", json={"email": email, "password": "new-strong-pass-123"}).status_code == 200


def test_reset_expired_token_rejected(auth_context):
    settings, client, app, http = auth_context
    email = unique_email()
    http.post("/api/v1/auth/register", json=registration_payload(email, "Expired Reset", "strong-pass-123"))
    service: AuthService = app.state.auth_service
    service.request_password_reset(email=email)
    raw = service.test_reset_token(email)
    query = client.collection(SupportingCollection.PASSWORD_RESET_TOKENS.value).where("token_hash", "==", __import__("app.services.auth", fromlist=["token_hash"]).token_hash(raw)).limit(1).get()
    assert query
    query[0].reference.update({"expires_at": datetime.now(UTC) - timedelta(minutes=1)})
    assert http.post("/api/v1/auth/password-reset/confirm", json={"token": raw, "new_password": "new-strong-pass-123"}).status_code == 400


def test_role_dependencies_and_ownership_contract(auth_context):
    from app.api.auth import (
        require_admin,
        require_judge,
        require_owner,
        require_participant,
    )
    settings, client, app, http = auth_context
    email = unique_email()
    http.post("/api/v1/auth/register", json=registration_payload(email, "Role User", "strong-pass-123"))
    auth = app.state.auth_service.authenticate(http.cookies.get("obsidian_access"))
    assert require_participant(auth).user.role == UserRole.PARTICIPANT
    with pytest.raises(Exception): require_judge(auth)
    with pytest.raises(Exception): require_admin(auth)
    require_owner(auth, auth.user.id)
    with pytest.raises(Exception): require_owner(auth, "other-user")

    for role, checker in ((UserRole.JUDGE, require_judge), (UserRole.ADMIN, require_admin)):
        role_email = unique_email()
        created = http.post("/api/v1/auth/register", json=registration_payload(role_email, role.value.title(), "strong-pass-123")).json()
        role_ref = client.collection(Collection.USERS.value).document(created["user"]["id"])
        role_ref.update({"role": role.value})
        role_user, role_token = app.state.auth_service.login(email=role_email, password="strong-pass-123")
        role_auth = app.state.auth_service.authenticate(role_token)
        assert checker(role_auth).user.role == role
        if role == UserRole.JUDGE:
            with pytest.raises(Exception): require_admin(role_auth)


def test_admin_provisions_judge_profile_login_and_assignment_scope(auth_context):
    _, client, _, http = auth_context
    admin_email = unique_email()
    admin = http.post("/api/v1/auth/register", json=registration_payload(admin_email, "Admin Operator", "strong-pass-123")).json()
    client.collection(Collection.USERS.value).document(admin["user"]["id"]).update({"role": UserRole.ADMIN.value})
    http.cookies.clear()
    assert http.post("/api/v1/auth/login", json={"email": admin_email, "password": "strong-pass-123"}).status_code == 200

    judge_email = unique_email()
    created = http.post(
        "/api/v1/admin/judging/judges",
        json={"email": judge_email, "full_name": "Judge Operator", "password": "judge-pass-123"},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["role"] == UserRole.JUDGE.value
    assert "password" not in created.text.lower()
    assert "password_hash" not in created.text.lower()

    user_id = body["id"]
    user = client.collection(Collection.USERS.value).document(user_id).get()
    profile = client.collection(Collection.JUDGES.value).document(user_id).get()
    participant = client.collection(Collection.PARTICIPANTS.value).document(user_id).get()
    assert user.exists and user.to_dict()["role"] == UserRole.JUDGE.value
    assert user.to_dict()["password_hash"].startswith("$argon2id$")
    assert "password" not in user.to_dict()
    assert profile.exists and profile.to_dict()["user_id"] == user_id
    assert not participant.exists
    assert http.post("/api/v1/admin/judging/judges", json={"email": judge_email, "full_name": "Duplicate", "password": "judge-pass-123"}).status_code == 409
    invalid = http.post("/api/v1/admin/judging/judges", json={"email": "invalid", "full_name": "", "password": "short"})
    assert invalid.status_code == 422

    category = http.post("/api/v1/admin/event-categories", json={"name": f"Judge Category {uuid4().hex[:8]}"})
    assert category.status_code == 201, category.text
    event = http.post(
        "/api/v1/admin/events",
        json={"code": f"JUDGE-{uuid4().hex[:8].upper()}", "name": "Judge Scope Event", "short_label": "Scope", "category_id": category.json()["id"], "capability": "INDIVIDUAL"},
    )
    assert event.status_code == 201, event.text
    event_id = event.json()["id"]
    assignment = http.post("/api/v1/admin/judging/assignments", json={"judge_id": user_id, "event_id": event_id})
    assert assignment.status_code == 201, assignment.text

    http.cookies.clear()
    login = http.post("/api/v1/auth/login", json={"email": judge_email, "password": "judge-pass-123"})
    assert login.status_code == 200 and login.json()["user"]["role"] == UserRole.JUDGE.value
    assert http.get("/api/v1/judge/profile").status_code == 200
    assert http.get("/api/v1/judge/assignments").json()[0]["event_id"] == event_id
    assert http.get(f"/api/v1/judge/events/{event_id}/participants").status_code == 200
    assert http.get("/api/v1/judge/events/unassigned-event/participants").status_code == 404


def test_non_admin_cannot_provision_judge_and_invalid_input_is_rejected(auth_context):
    _, _, _, http = auth_context
    participant_email = unique_email()
    assert http.post("/api/v1/auth/register", json=registration_payload(participant_email, "Participant", "strong-pass-123")).status_code == 201
    denied = http.post(
        "/api/v1/admin/judging/judges",
        json={"email": unique_email(), "full_name": "Blocked Judge", "password": "judge-pass-123"},
    )
    assert denied.status_code == 403
