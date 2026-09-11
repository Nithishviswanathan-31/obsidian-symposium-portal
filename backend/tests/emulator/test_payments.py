import base64
import hashlib
import hmac
import json
import os
import time
from datetime import UTC, datetime

import pytest

from app.core.config import Settings
from app.db.firestore import get_firestore_client
from app.services.payments import (
    CashfreeProvider,
    PaymentError,
    PaymentNotFound,
    PaymentService,
    TestPaymentProvider,
)

pytestmark=pytest.mark.emulator
def test_payment_service_uses_explicit_test_provider():
    project=os.environ.get("OBSIDIAN_TEST_PROJECT_ID"); host=os.environ.get("OBSIDIAN_TEST_EMULATOR_HOST")
    if not project or not host: pytest.skip("BLOCKED: explicit emulator host/test project absent; run scripts/test_emulator.ps1")
    settings=Settings(_env_file=None,app_env="test",firebase_project_id=project,firestore_emulator_host=host,jwt_signing_key="payment-test-"+"x"*32,payment_provider="test")
    service=PaymentService(get_firestore_client(settings),settings)
    assert isinstance(service.provider,TestPaymentProvider)


class FakeCashfreeClient:
    def __init__(self):
        self.payment_amount = 200.0

    def request(self, method, url, headers, json=None):
        if method == "POST":
            return type("Response", (), {"status_code": 200, "json": lambda self: {
                "order_id": json["order_id"], "order_amount": json["order_amount"],
                "order_currency": json["order_currency"], "payment_session_id": "session_emulator",
            }})()
        if url.endswith("/payments"):
            payment_amount = self.payment_amount
            return type("Response", (), {"status_code": 200, "json": lambda response: [{
                "cf_payment_id": "pay_emulator", "payment_status": "SUCCESS",
                "payment_amount": payment_amount, "payment_currency": "INR",
            }]})()
        return type("Response", (), {"status_code": 200, "json": lambda self: {
            "order_id": "obligation_emulator", "order_amount": 200.0,
            "order_currency": "INR", "order_status": "PAID",
        }})()


def test_cashfree_adapter_settlement_and_webhook_idempotency():
    project=os.environ.get("OBSIDIAN_TEST_PROJECT_ID"); host=os.environ.get("OBSIDIAN_TEST_EMULATOR_HOST")
    if not project or not host: pytest.skip("BLOCKED: explicit emulator host/test project absent; run scripts/test_emulator.ps1")
    settings=Settings(_env_file=None,app_env="test",firebase_project_id=project,firestore_emulator_host=host,jwt_signing_key="payment-test-"+"x"*32,cors_origins=["https://example.test"],payment_provider="cashfree",cashfree_client_id="key",cashfree_client_secret="secret",cashfree_webhook_secret="webhook")
    client=get_firestore_client(settings)
    now=datetime.now(UTC)
    client.collection("users").document("participant_emulator").set({"email":"participant@example.test","normalized_email":"participant@example.test","full_name":"Participant","password_hash":"$argon2id$v=19$m=65536,t=3,p=2$"+"x"*80,"role":"PARTICIPANT","is_active":True,"session_version":1,"created_at":now,"updated_at":now,"version":1,"schema_version":1})
    client.collection("participants").document("participant_emulator").set({"user_id":"participant_emulator","contact_phone":"9999999999","is_active":True,"created_at":now,"updated_at":now,"version":1,"schema_version":1})
    client.collection("payment_obligations").document("obligation_emulator").set({"registration_id":"registration_emulator","participant_user_id":"participant_emulator","amount_paise":20000,"status":"PENDING","amount_paid_paise":0,"currency":"INR","created_at":now,"updated_at":now,"version":1,"schema_version":1})
    client.collection("registrations").document("registration_emulator").set({"participant_user_id":"participant_emulator","payment_obligation_id":"obligation_emulator","status":"DRAFT","created_at":now,"updated_at":now,"version":1,"schema_version":1})
    provider=CashfreeProvider("key","secret","sandbox", "webhook", client=FakeCashfreeClient())
    service=PaymentService(client,settings.model_copy(update={"payments_enabled": True}),provider)
    order=service.create_order("participant_emulator","registration_emulator")
    assert order.amount_paise==20000 and order.provider_order_id=="obligation_emulator"
    repeated_order=service.create_order("participant_emulator","registration_emulator")
    assert repeated_order.id==order.id and repeated_order.provider_order_id==order.provider_order_id
    with pytest.raises(PaymentNotFound): service.verify("other_participant","registration_emulator","pay_emulator","signature")
    with pytest.raises(PaymentError):
        provider.client.payment_amount=199.0
        service.verify("participant_emulator","registration_emulator","pay_emulator","signature")
    provider.client.payment_amount=200.0
    obligation=service.verify("participant_emulator","registration_emulator","pay_emulator","signature")
    assert obligation is not None and obligation.status.value=="PAID"
    payload={"type":"PAYMENT_SUCCESS_WEBHOOK","data":{"order":{"order_id":"obligation_emulator","order_amount":200.0,"order_currency":"INR"},"payment":{"cf_payment_id":"pay_emulator","payment_status":"SUCCESS","payment_amount":200.0,"payment_currency":"INR"}}}
    raw=json.dumps(payload,separators=(",",":")).encode()
    timestamp=str(int(time.time()*1000))
    signature=base64.b64encode(hmac.new(b"webhook",timestamp.encode()+raw,hashlib.sha256).digest()).decode()
    assert service.webhook(raw,signature,timestamp,"2025-01-01") is True
    assert service.webhook(raw,signature,timestamp,"2025-01-01") is False
    assert client.collection("registrations").document("registration_emulator").get().to_dict()["status"]=="CONFIRMED"
