import json

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.services.payments import (
    PaymentError,
    PaymentService,
    ProviderNotConfigured,
    RazorpayProvider,
)


class FakeUtility:
    def __init__(self, valid=True):
        self.valid = valid
        self.payment_parameters = None
        self.webhook_parameters = None

    def verify_payment_signature(self, parameters):
        self.payment_parameters = parameters
        if not self.valid:
            raise ValueError("invalid")

    def verify_webhook_signature(self, body, signature, secret):
        self.webhook_parameters = (body, signature, secret)
        if not self.valid:
            raise ValueError("invalid")


class FakeClient:
    def __init__(self, valid=True):
        self.utility = FakeUtility(valid)
        self.order = self
        self.payment = self
        self.order_request = None
        self.payment_response = {
            "id": "pay_1",
            "order_id": "order_1",
            "amount": 20000,
            "currency": "INR",
            "status": "captured",
        }

    def create(self, data):
        self.order_request = data
        return {"id": "order_1", "amount": data["amount"], "currency": data["currency"]}

    def fetch(self, payment_id):
        assert payment_id == "pay_1"
        return self.payment_response


class FakeFirestore:
    def collection(self, _name):
        return object()


def provider(client=None):
    return RazorpayProvider("key_test", "secret_test", "webhook_test", client or FakeClient())


def test_missing_razorpay_credentials_fail_closed():
    with pytest.raises(ProviderNotConfigured):
        RazorpayProvider(None, "secret", "webhook")

    with pytest.raises(ValidationError):
        Settings(_env_file=None, payment_provider="razorpay", razorpay_key_id="key", razorpay_key_secret="secret")

    with pytest.raises(ProviderNotConfigured):
        PaymentService(FakeFirestore(), Settings(_env_file=None))


def test_order_creation_uses_authoritative_subunit_amount():
    client = FakeClient()
    order = provider(client).create_order(order_id="obligation_1", amount_paise=20000, currency="INR")
    assert client.order_request == {"amount": 20000, "currency": "INR", "receipt": "obligation_1"}
    assert order.order_id == "order_1" and order.amount_paise == 20000 and order.currency == "INR"


def test_payment_signature_and_provider_payment_are_verified():
    client = FakeClient()
    result = provider(client).verify_payment(order_id="order_1", payment_id="pay_1", signature="sig")
    assert client.utility.payment_parameters == {
        "razorpay_order_id": "order_1",
        "razorpay_payment_id": "pay_1",
        "razorpay_signature": "sig",
    }
    assert result.settled and result.amount_paise == 20000 and result.currency == "INR"


def test_invalid_payment_signature_fails():
    with pytest.raises(PaymentError, match="Invalid payment signature"):
        provider(FakeClient(valid=False)).verify_payment(order_id="order_1", payment_id="pay_1", signature="bad")


def test_payment_order_and_amount_mismatch_fail():
    client = FakeClient()
    client.payment_response["order_id"] = "other_order"
    with pytest.raises(PaymentError, match="Payment order mismatch"):
        provider(client).verify_payment(order_id="order_1", payment_id="pay_1", signature="sig")

    client = FakeClient()
    client.payment_response["amount"] = 100
    result = provider(client).verify_payment(order_id="order_1", payment_id="pay_1", signature="sig")
    assert result.amount_paise != 20000


def test_webhook_signature_and_payload_are_verified():
    client = FakeClient()
    raw = json.dumps(
        {
            "id": "evt_1",
            "event": "payment.captured",
            "payload": {"payment": {"entity": client.payment_response}},
        }
    ).encode()
    adapter = provider(client)
    assert adapter.verify_webhook_signature(raw, "signature")
    event = adapter.parse_webhook(raw)
    assert event.event_id == "evt_1" and event.payment_id == "pay_1" and event.settled
    assert client.utility.webhook_parameters == (raw.decode(), "signature", "webhook_test")


def test_invalid_webhook_signature_fails_closed():
    assert not provider(FakeClient(valid=False)).verify_webhook_signature(b"{}", "bad")


def test_service_selects_razorpay_provider():
    settings = Settings(
        _env_file=None,
        payment_provider="razorpay",
        razorpay_key_id="key",
        razorpay_key_secret="secret",
        payment_webhook_secret="webhook",
    )
    service = PaymentService(FakeFirestore(), settings)
    assert isinstance(service.provider, RazorpayProvider)
