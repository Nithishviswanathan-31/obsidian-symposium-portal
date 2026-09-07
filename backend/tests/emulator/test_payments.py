import json
import os
from datetime import UTC, datetime

import pytest

from app.core.config import Settings
from app.db.firestore import get_firestore_client
from app.services.payments import (
    PaymentError,
    PaymentNotFound,
    PaymentService,
    RazorpayProvider,
    TestPaymentProvider,
)

pytestmark=pytest.mark.emulator
def test_payment_service_uses_explicit_test_provider():
    project=os.environ.get("OBSIDIAN_TEST_PROJECT_ID"); host=os.environ.get("OBSIDIAN_TEST_EMULATOR_HOST")
    if not project or not host: pytest.skip("BLOCKED: explicit emulator host/test project absent; run scripts/test_emulator.ps1")
    settings=Settings(_env_file=None,app_env="test",firebase_project_id=project,firestore_emulator_host=host,jwt_signing_key="payment-test-"+"x"*32,payment_provider="test")
    service=PaymentService(get_firestore_client(settings),settings)
    assert isinstance(service.provider,TestPaymentProvider)


class FakeUtility:
    def verify_payment_signature(self, parameters):
        self.payment_parameters = parameters

    def verify_webhook_signature(self, body, signature, secret):
        self.webhook_parameters = (body, signature, secret)


class FakeRazorpayClient:
    def __init__(self):
        self.utility = FakeUtility()
        self.order = self
        self.payment = self
        self.payment_response = {
            "id": "pay_emulator",
            "order_id": "order_emulator",
            "amount": 20000,
            "currency": "INR",
            "status": "captured",
        }

    def create(self, data):
        return {"id": "order_emulator", "amount": data["amount"], "currency": data["currency"]}

    def fetch(self, payment_id):
        assert payment_id == "pay_emulator"
        return self.payment_response


def test_razorpay_adapter_settlement_and_webhook_idempotency():
    project=os.environ.get("OBSIDIAN_TEST_PROJECT_ID"); host=os.environ.get("OBSIDIAN_TEST_EMULATOR_HOST")
    if not project or not host: pytest.skip("BLOCKED: explicit emulator host/test project absent; run scripts/test_emulator.ps1")
    settings=Settings(_env_file=None,app_env="test",firebase_project_id=project,firestore_emulator_host=host,jwt_signing_key="payment-test-"+"x"*32,payment_provider="razorpay",razorpay_key_id="key",razorpay_key_secret="secret",payment_webhook_secret="webhook")
    client=get_firestore_client(settings)
    now=datetime.now(UTC)
    client.collection("payment_obligations").document("obligation_emulator").set({"registration_id":"registration_emulator","participant_user_id":"participant_emulator","amount_paise":20000,"status":"PENDING","amount_paid_paise":0,"currency":"INR","created_at":now,"updated_at":now,"version":1,"schema_version":1})
    client.collection("registrations").document("registration_emulator").set({"participant_user_id":"participant_emulator","payment_obligation_id":"obligation_emulator","status":"DRAFT","created_at":now,"updated_at":now,"version":1,"schema_version":1})
    provider=RazorpayProvider("key","secret","webhook",FakeRazorpayClient())
    service=PaymentService(client,settings,provider)
    order=service.create_order("participant_emulator","registration_emulator")
    assert order.amount_paise==20000 and order.provider_order_id=="order_emulator"
    repeated_order=service.create_order("participant_emulator","registration_emulator")
    assert repeated_order.id==order.id and repeated_order.provider_order_id==order.provider_order_id
    with pytest.raises(PaymentNotFound): service.verify("other_participant","registration_emulator","pay_emulator","signature")
    with pytest.raises(PaymentError):
        provider.client.payment_response["amount"]=19900
        service.verify("participant_emulator","registration_emulator","pay_emulator","signature")
    provider.client.payment_response["amount"]=20000
    obligation=service.verify("participant_emulator","registration_emulator","pay_emulator","signature")
    assert obligation is not None and obligation.status.value=="PAID"
    payload={"id":"event_emulator","event":"payment.captured","payload":{"payment":{"entity":provider.client.payment_response}}}
    raw=json.dumps(payload).encode()
    assert service.webhook(raw,"signature") is True
    assert service.webhook(raw,"signature") is False
    assert client.collection("registrations").document("registration_emulator").get().to_dict()["status"]=="CONFIRMED"
