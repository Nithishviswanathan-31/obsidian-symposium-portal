import base64
import io
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api.auth import get_authenticated_user
from app.core.config import Settings
from app.db.firestore import get_firestore_client
from app.main import create_app
from app.models.auth import ParticipantDocument, UserDocument
from app.models.events import EventDocument
from app.schemas.payments import ManualPaymentInput, ManualReviewInput
from app.schemas.registration import SelectedEventInput
from app.services.manual_payments import ManualPaymentService
from app.services.payments import (
    PaymentConflict,
    PaymentNotFound,
    PaymentsDisabled,
    PaymentService,
    TestPaymentProvider,
)
from app.services.registrations import (
    RegistrationConflict,
    RegistrationService,
    RegistrationValidation,
)

pytestmark = pytest.mark.emulator


@pytest.fixture
def context():
    project = os.environ.get("OBSIDIAN_TEST_PROJECT_ID")
    host = os.environ.get("OBSIDIAN_TEST_EMULATOR_HOST")
    if not project or not host:
        pytest.skip("Run scripts/test_emulator.ps1 with an isolated emulator")
    settings = Settings(_env_file=None, app_env="test", firebase_project_id=project, firestore_emulator_host=host, jwt_signing_key="manual-test-" + "x" * 32)
    client = get_firestore_client(settings)
    return client, settings, RegistrationService(client, payments_enabled=False), ManualPaymentService(client, settings)


def seed(context, members=1, multiple=False, capacity=None):
    client, _, registrations, _ = context
    stamp = datetime.now(UTC)
    uid = uuid4().hex
    roster = [uid] + [uuid4().hex for _ in range(max(members, 4) - 1)]
    for index, member in enumerate(roster):
        client.collection("users").document(member).set(UserDocument(id=member, full_name=f"Student {index}", email=f"{member}@example.com", normalized_email=f"{member}@example.com", password_hash="unusable-test-hash-" + "x" * 32, created_at=stamp, updated_at=stamp).to_firestore())
        client.collection("participants").document(member).set(ParticipantDocument(id=member, user_id=member, college="Test College", department="Computing", course="MCA", student_id="REG-123", contact_phone="9000000001", created_at=stamp, updated_at=stamp).to_firestore())
    team_id = uuid4().hex
    if members > 1:
        client.collection("teams").document(team_id).set({"name": "Cyber Warriors", "owner_user_id": uid, "active": True, "created_at": stamp, "updated_at": stamp})
        for member in roster:
            client.collection("team_members").document(f"{team_id}:{member}").set({"team_id": team_id, "participant_user_id": member, "added_by_user_id": uid, "active": True, "created_at": stamp, "updated_at": stamp})
    selected = []
    for name in (["Byte & Knight", "AdZap", "CipherTalk"] if multiple else ["CipherTalk" if members > 1 else "Byte & Knight"]):
        eid = uuid4().hex
        event = EventDocument(id=eid, code=f"EV-{eid}", name=name, short_label=name, category_id="test", capability="TEAM" if members > 1 else "INDIVIDUAL", min_team_size=2 if members > 1 else None, max_team_size=4 if members > 1 else None, status="OPEN", is_active=True, is_published=True, registration_open=True, capacity=capacity, created_at=stamp, updated_at=stamp)
        client.collection("events").document(eid).set(event.to_firestore())
        selected.append(SelectedEventInput(event_code=event.code, participation_type=event.capability.value, team_id=team_id if members > 1 else None, roster_participant_ids=roster[:members] if members > 1 else None))
    registration = registrations.create_registration(uid, selected)
    return uid, registration, selected, roster


def screenshot():
    buffer = io.BytesIO()
    Image.new("RGB", (10, 10), "white").save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


@pytest.mark.parametrize("mode", ["utr", "screenshot", "both"])
def test_submission_review_and_security(context, mode):
    client, settings, registrations, manual = context
    uid, reg, selected, _ = seed(context, multiple=True)
    assert reg.status.value == "PENDING_PAYMENT"
    assert registrations.payments.get_by_id(reg.payment_obligation_id).amount_paise == 45000
    payload = ManualPaymentInput(utr="UTR123" if mode != "screenshot" else None, screenshot=screenshot() if mode != "utr" else None)
    with pytest.raises(PaymentNotFound): manual.submit("other", reg.id, payload)
    submitted = manual.submit(uid, reg.id, payload)
    key = submitted["payment"]["id"]
    assert submitted["payment"]["status"] == "PENDING_VERIFICATION"
    assert submitted["payment"]["receipt"] is None
    assert submitted["settings"]["upi_id"] == "7904243181-2@ybl"
    assert submitted["settings"]["payee_name"] == "Nithish Viswanathan"
    assert submitted["settings"]["payment_mobile"] == "7904243181"
    assert submitted["settings"]["qr_image"] == "/payment/phonepe-qr.png"
    with pytest.raises(PaymentConflict): manual.submit(uid, reg.id, payload)
    with pytest.raises(PaymentNotFound): manual.current("other", reg.id)
    with pytest.raises(PaymentNotFound): manual.proof(key, "other")
    if mode != "utr":
        assert manual.proof(key, uid)["mime"] == "image/png"
        assert manual.proof(key, "admin", True)["bytes"]
    row = next(row for row in manual.list_reviews() if row["id"] == key)
    assert [event["event_name"] for event in row["events"]] == [event["event_name"] for event in manual.context._participation_rows(reg.id)]
    assert {event["event_name"] for event in row["events"]} == {"Byte & Knight", "AdZap", "CipherTalk"}
    assert row["college"] == "Test College" and row["student_id"] == "REG-123" and row["amount_due_paise"] == 45000
    approve = ManualReviewInput(action="APPROVE")
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: manual.review(key, "admin", approve), range(2)))
    assert all(result["status"] == "PAID" for result in results)
    paid = registrations.payments.get_by_id(reg.payment_obligation_id)
    assert paid.amount_paid_paise == paid.amount_paise and paid.status.value == "PAID"
    assert registrations.registrations.get_by_id(reg.id).status.value == "CONFIRMED"
    receipt = results[0]["receipt"]
    assert receipt["amount_paise"] == 45000 and len(receipt["events"]) == 3
    assert receipt["registration_number"] == reg.registration_number and receipt["payment_method"] == "Manual UPI"
    assert client.collection("audit_logs").document(f"{key}:APPROVED").get().exists
    assert client.collection("notifications").document(f"{key}:APPROVED").get().exists
    assert client.collection("notification_recipients").document(f"{key}:APPROVED:{uid}").get().exists
    assert client.collection("notifications").document(f"{key}:SUBMITTED").get().exists
    with pytest.raises(PaymentConflict): manual.review(key, "admin", ManualReviewInput(action="REJECT", reason="Late rejection"))
    provider = TestPaymentProvider()
    with pytest.raises(PaymentsDisabled): PaymentService(client, settings, provider).create_order(uid, reg.id)
    assert provider.orders == {}
    with pytest.raises(RegistrationConflict): registrations.create_registration(uid, selected)


def test_reject_resubmit_and_concurrent_submit(context):
    client, _, _, manual = context
    uid, reg, _, _ = seed(context)
    payload = ManualPaymentInput(utr="REF123")
    def attempt(_):
        try: return manual.submit(uid, reg.id, payload)
        except PaymentConflict: return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(attempt, range(2)))
    assert sum(value is not None for value in outcomes) == 1
    key = next(value for value in outcomes if value)["payment"]["id"]
    manual.review(key, "admin", ManualReviewInput(action="REJECT", reason="UTR not found"))
    assert manual.current(uid, reg.id)["payment"]["rejection_reason"] == "UTR not found"
    assert client.collection("registrations").document(reg.id).get().to_dict()["status"] == "PENDING_PAYMENT"
    assert client.collection("notifications").document(f"{key}:REJECTED").get().exists
    new = manual.submit(uid, reg.id, ManualPaymentInput(screenshot=screenshot()))["payment"]
    assert new["id"] != key and new["status"] == "PENDING_VERIFICATION"
    manual.review(new["id"], "admin", ManualReviewInput(action="APPROVE"))


@pytest.mark.parametrize("members", [1, 2, 3, 4])
def test_team_roster_amount_and_settlement(context, members):
    _, _, registrations, manual = context
    uid, reg, selected, roster = seed(context, members=members)
    assert registrations.payments.get_by_id(reg.payment_obligation_id).amount_paise == members * 15000
    parts = registrations._detail(uid, reg)[2]
    assert parts[0].roster_snapshot == roster[:members]
    key = manual.submit(uid, reg.id, ManualPaymentInput(utr="TEAM123"))["payment"]["id"]
    row = next(row for row in manual.list_reviews() if row["id"] == key)
    assert row["events"][0]["team_name"] == ("Cyber Warriors" if members > 1 else "")
    assert row["events"][0]["selected_member_count"] == members
    paid = manual.review(key, "admin", ManualReviewInput(action="APPROVE"))
    assert paid["receipt"]["events"][0]["selected_member_count"] == members
    assert paid["receipt"]["amount_paise"] == members * 15000
    assert row["amount_paise"] == row["amount_due_paise"] == members * 15000
    assert manual.current(uid, reg.id)["payment"]["amount_paise"] == members * 15000
    assert registrations.registrations.get_by_id(reg.id).status.value == "CONFIRMED"
    if members > 1:
        with pytest.raises(RegistrationValidation, match="leader"):
            registrations.create_registration(roster[1], selected)


def test_capacity(context):
    _, _, registrations, _ = context
    _, _, selected, _ = seed(context, capacity=1)
    with pytest.raises(RegistrationConflict, match="capacity"):
        registrations.create_registration(uuid4().hex, selected)


def test_http_rbac_and_untrusted_fields(context):
    from types import SimpleNamespace
    _, settings, _, manual = context
    uid, reg, _, _ = seed(context)
    app = create_app(settings)
    actor = SimpleNamespace(user=SimpleNamespace(id=uid, role="PARTICIPANT"))
    with TestClient(app) as http:
        assert http.get("/api/v1/admin/manual-payments").status_code == 401
        assert http.get(f"/api/v1/me/registrations/{reg.id}/manual-payment").status_code == 401
        app.dependency_overrides[get_authenticated_user] = lambda: actor
        assert http.get("/api/v1/admin/manual-payments").status_code == 403
        assert http.put("/api/v1/admin/payment-settings", json={}).status_code == 403
        detail = http.get(f"/api/v1/me/registrations/{reg.id}")
        assert detail.status_code == 200 and detail.json()["status"] == "PENDING_PAYMENT"
        assert "DRAFT" not in http.get("/api/v1/me/registrations").text
        assert http.post(f"/api/v1/me/registrations/{reg.id}/manual-payment", json={}).status_code == 422
        assert http.post(f"/api/v1/me/registrations/{reg.id}/manual-payment", json={"utr": "ABC", "amount_paise": 1}).status_code == 422
        result = http.post(f"/api/v1/me/registrations/{reg.id}/manual-payment", json={"utr": "ABC", "screenshot": screenshot()})
        assert result.status_code == 201, result.text
        key = result.json()["payment"]["id"]
        assert http.get(f"/api/v1/me/manual-payments/{key}/proof").headers["cache-control"] == "private, no-store"
        assert http.post(f"/api/v1/admin/manual-payments/{key}/review", json={"action": "APPROVE"}).status_code == 403
        actor.user.id = "other"
        assert http.get(f"/api/v1/me/manual-payments/{key}/proof").status_code == 404
        actor.user.role = "ADMIN"
        assert http.post(f"/api/v1/admin/manual-payments/{key}/review", json={"action": "REJECT"}).status_code == 422
        settings_body = {key: value for key, value in manual.payment_settings().items() if key != "manual_payment_enabled"}
        settings_body["instructions"] = "Fixture instructions"
        assert http.put("/api/v1/admin/payment-settings", json=settings_body).status_code == 200
        assert http.get("/api/v1/admin/payment-settings").json()["instructions"] == "Fixture instructions"


def test_historical_obligation_receipt_report_unchanged_after_fee_edit(context):
    from app.services.admin import AdminService
    client, _, registrations, manual = context
    uid, reg, selected, roster = seed(context)
    # Explicit legacy obligation simulates a pre-change registration.
    client.collection("payment_obligations").document(reg.payment_obligation_id).update({"amount_paise": 20000})
    part = registrations._detail(uid, reg)[2][0]
    client.collection("events").document(part.event_id).update({"fee_paise": 15000})
    assert registrations.create_registration(roster[1], selected, quote=True)["amount_paise"] == 15000
    order = manual.submit(uid, reg.id, ManualPaymentInput(utr="HISTORICAL123"))["payment"]
    assert order["amount_paise"] == 20000
    result = manual.review(order["id"], "admin", ManualReviewInput(action="APPROVE"))
    assert result["receipt"]["amount_paise"] == 20000
    payment = registrations.payments.get_by_id(reg.payment_obligation_id)
    before = payment.model_dump()
    client.collection("events").document(part.event_id).update({"fee_paise": 17500})
    assert registrations.payments.get_by_id(payment.id).model_dump() == before
    assert manual.current(uid, reg.id)["payment"]["receipt"]["amount_paise"] == 20000
    assert AdminService(client).row("registrations", reg)["amount_paid_paise"] == 20000
