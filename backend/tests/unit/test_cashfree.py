import base64
import hashlib
import hmac
import json
import time

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.services.payments import (
    CashfreeProvider,
    PaymentError,
    PaymentsDisabled,
    PaymentService,
    ProviderNotConfigured,
    TestPaymentProvider,
)


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code

    def json(self):
        return self.payload


class FakeCashfreeClient:
    def __init__(self, order_status="PAID", payment_amount=200.0):
        self.calls = []
        self.order_status = order_status
        self.payment_amount = payment_amount

    def request(self, method, url, headers, json=None):
        self.calls.append((method, url, headers, json))
        if url.endswith("/orders") and method == "POST":
            return FakeResponse({
                "order_id": json["order_id"],
                "order_amount": json["order_amount"],
                "order_currency": json["order_currency"],
                "payment_session_id": "session_1",
            })
        if url.endswith("/payments"):
            return FakeResponse([{
                "cf_payment_id": "cf_pay_1",
                "payment_status": "SUCCESS",
                "payment_amount": self.payment_amount,
                "payment_currency": "INR",
            }])
        return FakeResponse({
            "order_id": "order_1",
            "order_amount": 200.0,
            "order_currency": "INR",
            "order_status": self.order_status,
        })


def provider(client=None, environment="sandbox"):
    return CashfreeProvider("client", "client-secret", environment, "webhook-secret", client=client or FakeCashfreeClient())


def test_missing_cashfree_credentials_fail_closed():
    with pytest.raises(ProviderNotConfigured):
        CashfreeProvider(None, "secret", "sandbox", "webhook")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, payments_enabled=True, payment_provider="cashfree", cashfree_client_id="client")
    with pytest.raises(ProviderNotConfigured):
        PaymentService(object(), Settings(_env_file=None))


def test_sandbox_order_uses_rupee_amount_and_session():
    client = FakeCashfreeClient()
    order = provider(client).create_order(
        order_id="order_1", amount_paise=20000, currency="INR",
        customer_details={"customer_id": "u1", "customer_name": "A", "customer_email": "a@example.com", "customer_phone": "9999999999"},
        return_url="https://example.test/payment-result",
    )
    method, url, headers, body = client.calls[0]
    assert method == "POST" and url == "https://sandbox.cashfree.com/pg/orders"
    assert headers["x-api-version"] == "2025-01-01" and "x-client-secret" in headers
    assert body["order_amount"] == 200.0 and body["order_currency"] == "INR"
    assert order.payment_session_id == "session_1"


def test_production_endpoint_selection():
    client = FakeCashfreeClient()
    provider(client, "production").create_order(
        order_id="order_1", amount_paise=20000, currency="INR",
        customer_details={"customer_id": "u1", "customer_name": "A", "customer_email": "a@example.com", "customer_phone": "9999999999"},
        return_url="https://example.test/payment-result",
    )
    assert client.calls[0][1] == "https://api.cashfree.com/pg/orders"


@pytest.mark.parametrize("status", ["ACTIVE", "EXPIRED", "TERMINATED"])
def test_unpaid_order_statuses_are_not_settled(status):
    client = FakeCashfreeClient()
    client.order_status = status
    assert not provider(client).verify_payment(order_id="order_1").settled


def test_paid_order_and_payment_amount_are_server_verified():
    client = FakeCashfreeClient()
    client.order_status = "PAID"
    assert provider(client).verify_payment(order_id="order_1").settled
    client.payment_amount = 199.0
    with pytest.raises(PaymentError, match="amount or currency mismatch"):
        provider(client).verify_payment(order_id="order_1")


def test_webhook_uses_raw_body_timestamp_and_version():
    raw = json.dumps({
        "type": "PAYMENT_SUCCESS_WEBHOOK",
        "data": {"order": {"order_id": "order_1"}, "payment": {
            "cf_payment_id": "cf_pay_1", "payment_status": "SUCCESS",
            "payment_amount": 200.0, "payment_currency": "INR",
        }},
    }, separators=(",", ":")).encode()
    timestamp = str(int(time.time() * 1000))
    signature = base64.b64encode(hmac.new(b"webhook-secret", timestamp.encode() + raw, hashlib.sha256).digest()).decode()
    adapter = provider()
    assert adapter.verify_webhook_signature(raw, signature, timestamp, "2025-01-01")
    assert not adapter.verify_webhook_signature(raw + b" ", signature, timestamp, "2025-01-01")
    assert not adapter.verify_webhook_signature(raw, signature, timestamp, "2023-08-01")
    event = adapter.parse_webhook(raw)
    assert event.settled and event.order_id == "order_1" and event.payment_id == "cf_pay_1"


@pytest.mark.parametrize("event_type", ["PAYMENT_FAILED_WEBHOOK", "PAYMENT_USER_DROPPED_WEBHOOK"])
def test_failed_and_user_dropped_webhooks_do_not_settle(event_type):
    raw = json.dumps({
        "type": event_type,
        "data": {"order": {"order_id": "order_1"}, "payment": {
            "cf_payment_id": "cf_pay_1", "payment_status": "FAILED",
            "payment_amount": 200.0, "payment_currency": "INR",
        }},
    }).encode()
    event = provider().parse_webhook(raw)
    assert not event.settled and event.event_type == event_type


def test_service_selects_cashfree_provider():
    settings = Settings(
        _env_file=None, app_env="test", payment_provider="cashfree",
        cashfree_client_id="client", cashfree_client_secret="secret", cashfree_webhook_secret="webhook",
    )
    class FakeFirestore:
        def collection(self, _name):
            return object()

    service = PaymentService(FakeFirestore(), settings, provider=provider())
    assert service.provider.name == "cashfree"
    assert not settings.payments_enabled


def test_disabled_payments_fail_before_firestore_or_provider_order_creation():
    settings = Settings(_env_file=None, app_env="test", payments_enabled=False, payment_provider="test")
    test_provider = TestPaymentProvider()

    class FakeFirestore:
        def collection(self, _name):
            return object()

    service = PaymentService(FakeFirestore(), settings, provider=test_provider)

    with pytest.raises(PaymentsDisabled, match="Online payments are temporarily unavailable"):
        service.create_order("participant_1", "registration_1")

    assert test_provider.orders == {}
