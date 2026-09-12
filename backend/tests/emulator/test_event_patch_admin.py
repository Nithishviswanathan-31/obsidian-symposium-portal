"""Real Firestore PATCH, pricing and additional-Admin regression coverage."""
import importlib.util
import os
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.firestore import get_firestore_client
from app.main import create_app
from app.services.auth import AuthService

spec = importlib.util.spec_from_file_location("admin_bootstrap_test", Path(__file__).resolve().parents[2] / "scripts" / "bootstrap_admin.py")
assert spec is not None and spec.loader is not None
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)
create_admin = bootstrap.create_admin

pytestmark = pytest.mark.emulator


@pytest.fixture
def context():
    host = os.environ.get("OBSIDIAN_TEST_EMULATOR_HOST")
    project = os.environ.get("OBSIDIAN_TEST_PROJECT_ID")
    if not host or not project:
        pytest.skip("Run scripts/test_emulator.ps1")
    settings = Settings(_env_file=None, app_env="test", firebase_project_id=project,
                        firestore_emulator_host=host, jwt_signing_key="patch-test-" + "x" * 32)
    db = get_firestore_client(settings)
    auth = AuthService(db, settings)
    email = f"admin-{uuid4().hex}@example.com"
    password = "emulator-only-pass-123"
    first, _ = auth.register(email=email, full_name="Existing Admin", password=password)
    db.collection("users").document(first["id"]).update({"role": "ADMIN"})
    second_email = f"second-{uuid4().hex}@example.com"
    second_id = create_admin(settings, second_email, "Second Admin", password, actor_id=first["id"])
    with TestClient(create_app(settings), base_url="https://testserver") as http:
        login = http.post("/api/v1/auth/login", json={"email": second_email, "password": password})
        assert login.status_code == 200
        assert login.json()["user"]["role"] == "ADMIN"
        assert "password" not in login.text
        stored = db.collection("users").document(second_id).get().to_dict()
        assert stored["password_hash"].startswith("$argon2")
        assert auth.verify_password(password, stored["password_hash"])
        assert "password" not in stored
        yield db, http, auth, settings, second_id


def test_second_admin_permissions_and_patch(context, caplog):
    db, http, _, _, _ = context
    for path in ["dashboard", "registrations", "participants", "teams", "events", "payments", "reports/payments.csv"]:
        response = http.get(f"/api/v1/admin/{path}")
        assert response.status_code == 200, response.text
        assert "password_hash" not in response.text
    category = http.post("/api/v1/admin/event-categories", json={"name": uuid4().hex}).json()
    created = http.post("/api/v1/admin/events", json={"code": uuid4().hex, "name": "Patch target", "short_label": "Patch",
        "category_id": category["id"], "capability": "INDIVIDUAL", "description": "Keep this", "capacity": 50})
    assert created.status_code == 201, created.text
    old = created.json()
    path = f"/api/v1/admin/events/{old['id']}"
    response = http.patch(path, json={"name": "Updated", "fee_paise": 17500})
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["name"] == "Updated" and updated["fee_paise"] == 17500
    for key in old.keys() - {"name", "fee_paise", "updated_at", "version"}:
        assert updated[key] == old[key]
    assert updated["version"] == old["version"] + 1
    assert http.get(path).json() == updated
    assert http.patch(path, json={"fee_paise": 15000}).json()["fee_paise"] == 15000
    assert http.patch(path, json={"description": None}).json()["description"] is None
    assert http.patch(path, json={"is_published": True, "status": "OPEN"}).status_code == 200
    for body in [{"fee_paise": -1}, {"fee_paise": "15000"}, {"name": None}, {"category_id": "missing"},
                 {"id": "other"}, {"symposium_id": "invalid"}, {"capacity": 0}, {"capability": "TEAM"}]:
        assert http.patch(path, json=body).status_code == 422, body
    assert http.patch("/api/v1/admin/events/missing", json={"name": "No"}).status_code == 404
    assert http.patch("/api/v1/admin/symposiums/invalid/events/other", json={"name": "No"}).status_code == 404
    assert "emulator-only-pass-123" not in caplog.text


@pytest.mark.parametrize("role", ["PARTICIPANT", "JUDGE"])
def test_non_admin_patch_and_account_creation_rejected(context, role):
    db, http, auth, settings, _ = context
    email = f"{uuid4().hex}@example.com"
    user, _ = auth.register(email=email, full_name="Non Admin", password="emulator-only-pass-123")
    db.collection("users").document(user["id"]).update({"role": role})
    http.post("/api/v1/auth/login", json={"email": email, "password": "emulator-only-pass-123"})
    assert http.patch("/api/v1/admin/events/anything", json={"name": "Denied"}).status_code == 403
    with pytest.raises(SystemExit, match="active existing ADMIN"):
        create_admin(settings, f"{uuid4().hex}@example.com", "Denied", "emulator-only-pass-123", actor_id=user["id"])
    http.post("/api/v1/auth/logout")
    assert http.patch("/api/v1/admin/events/anything", json={"name": "Denied"}).status_code == 401
