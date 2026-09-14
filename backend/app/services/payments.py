"""Payment orchestration and the Cashfree hosted-checkout adapter."""

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol, cast
from uuid import NAMESPACE_URL, uuid5

import httpx
from google.api_core.exceptions import AlreadyExists
from google.cloud.firestore_v1 import Client

from app.core.config import Settings
from app.db.collections import Collection, SupportingCollection
from app.models.registration import (
    PaymentObligationDocument,
    PaymentOrderDocument,
    PaymentOrderStatus,
    PaymentStatus,
    RegistrationStatus,
)
from app.repositories.firestore import FirestoreRepository
from app.repositories.transactions import run_transaction


class PaymentError(ValueError):
    pass


from app.core.pricing import EVENT_FEE_PAISE

CHARGE_PAISE = EVENT_FEE_PAISE


class ProviderNotConfigured(PaymentError):
    pass


class PaymentsDisabled(PaymentError):
    pass


class PaymentConflict(PaymentError):
    pass


class PaymentNotFound(LookupError):
    pass


@dataclass(frozen=True)
class ProviderOrder:
    order_id: str
    provider: str
    amount_paise: int
    currency: str
    payment_session_id: str | None = None


@dataclass(frozen=True)
class VerifiedPayment:
    payment_id: str
    order_id: str
    amount_paise: int
    currency: str
    settled: bool


@dataclass(frozen=True)
class ProviderWebhook:
    event_id: str
    payment_id: str
    order_id: str
    amount_paise: int
    currency: str
    settled: bool
    event_type: str = ""


class PaymentProvider(Protocol):
    name: str

    def create_order(
        self,
        *,
        order_id: str,
        amount_paise: int,
        currency: str,
        customer_details: dict[str, str] | None = None,
        return_url: str | None = None,
    ) -> ProviderOrder: ...

    def verify_payment(
        self, *, order_id: str, payment_id: str = "", signature: str = ""
    ) -> VerifiedPayment: ...

    def verify_webhook_signature(
        self,
        raw: bytes,
        signature: str,
        timestamp: str = "",
        version: str = "",
    ) -> bool: ...

    def parse_webhook(self, raw: bytes) -> ProviderWebhook: ...


class UnconfiguredPaymentProvider:
    """Provider placeholder that keeps manual settlement available."""

    name = "unconfigured"

    def create_order(self, **_: Any) -> ProviderOrder:
        raise ProviderNotConfigured("Payment provider is not configured")

    def verify_payment(self, **_: Any) -> VerifiedPayment:
        raise ProviderNotConfigured("Payment provider is not configured")

    def verify_webhook_signature(self, raw: bytes, signature: str, timestamp: str = "", version: str = "") -> bool:
        del raw, signature, timestamp, version
        raise ProviderNotConfigured("Payment provider is not configured")

    def parse_webhook(self, raw: bytes) -> ProviderWebhook:
        raise ProviderNotConfigured("Payment provider is not configured")


class CashfreeProvider:
    """Cashfree Payment Gateway adapter using hosted web checkout."""

    name = "cashfree"
    api_version = "2025-01-01"

    def __init__(
        self,
        client_id: str | None,
        client_secret: str | None,
        environment: str,
        webhook_secret: str | None,
        api_version: str = api_version,
        webhook_version: str = api_version,
        webhook_tolerance_seconds: int = 300,
        client: Any | None = None,
    ):
        if not client_id or not client_secret or not webhook_secret:
            raise ProviderNotConfigured("Cashfree configuration is incomplete")
        if environment not in {"sandbox", "production"}:
            raise ProviderNotConfigured("Cashfree environment is invalid")
        self.client_id = client_id
        self.client_secret = client_secret
        self.environment = environment
        self.webhook_secret = webhook_secret
        self.api_version = api_version
        self.webhook_version = webhook_version
        self.webhook_tolerance_seconds = webhook_tolerance_seconds
        self.base_url = (
            "https://api.cashfree.com/pg"
            if environment == "production"
            else "https://sandbox.cashfree.com/pg"
        )
        self.client = client or httpx.Client(timeout=15.0)

    def _headers(self, *, idempotency_key: str | None = None) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "x-client-id": self.client_id,
            "x-client-secret": self.client_secret,
            "x-api-version": self.api_version,
        }
        if idempotency_key:
            headers["x-idempotency-key"] = idempotency_key
        return headers

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        try:
            response = self.client.request(
                method,
                f"{self.base_url}{path}",
                headers=self._headers(idempotency_key=idempotency_key),
                json=json_body,
            )
        except httpx.HTTPError as exc:
            raise PaymentError("Cashfree API request failed") from exc
        if response.status_code >= 400:
            raise PaymentError("Cashfree API request failed")
        try:
            return response.json()
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise PaymentError("Cashfree returned an invalid response") from exc

    @staticmethod
    def _amount_paise(value: Any) -> int:
        try:
            amount = Decimal(str(value)) * 100
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise PaymentError("Cashfree returned an invalid amount") from exc
        if amount != amount.to_integral_value() or amount < 0:
            raise PaymentError("Cashfree returned an invalid amount")
        return int(amount)

    def create_order(
        self,
        *,
        order_id: str,
        amount_paise: int,
        currency: str,
        customer_details: dict[str, str] | None = None,
        return_url: str | None = None,
    ) -> ProviderOrder:
        if currency != "INR" or not customer_details or not return_url:
            raise PaymentError("Cashfree order details are incomplete")
        amount_rupees = float((Decimal(amount_paise) / 100).quantize(Decimal("0.01")))
        payload = {
            "order_id": order_id,
            "order_amount": amount_rupees,
            "order_currency": currency,
            "customer_details": customer_details,
            "order_meta": {"return_url": return_url},
        }
        response = self._request(
            "POST",
            "/orders",
            json_body=payload,
            idempotency_key=str(uuid5(NAMESPACE_URL, f"obsidian:cashfree:create:{order_id}")),
        )
        try:
            provider_order_id = str(response["order_id"])
            session_id = str(response["payment_session_id"])
            returned_amount = self._amount_paise(response["order_amount"])
            returned_currency = str(response["order_currency"])
        except (KeyError, TypeError, ValueError) as exc:
            raise PaymentError("Cashfree returned an invalid order response") from exc
        if provider_order_id != order_id or returned_amount != amount_paise or returned_currency != currency or not session_id:
            raise PaymentError("Cashfree order amount or currency mismatch")
        return ProviderOrder(provider_order_id, self.name, returned_amount, returned_currency, session_id)

    def verify_payment(self, *, order_id: str, payment_id: str = "", signature: str = "") -> VerifiedPayment:
        del signature
        order = self._request("GET", f"/orders/{order_id}")
        try:
            fetched_order_id = str(order["order_id"])
            amount_paise = self._amount_paise(order["order_amount"])
            currency = str(order["order_currency"])
            status = str(order["order_status"])
        except (KeyError, TypeError, ValueError) as exc:
            raise PaymentError("Cashfree returned an invalid order response") from exc
        if fetched_order_id != order_id:
            raise PaymentError("Payment order mismatch")
        if status != "PAID":
            return VerifiedPayment(payment_id, order_id, amount_paise, currency, False)
        payments = self._request("GET", f"/orders/{order_id}/payments")
        if not isinstance(payments, list):
            raise PaymentError("Cashfree returned invalid payment details")
        successful = [item for item in payments if isinstance(item, dict) and str(item.get("payment_status")) == "SUCCESS"]
        if payment_id:
            successful = [item for item in successful if str(item.get("cf_payment_id")) == payment_id]
        if not successful:
            raise PaymentError("Cashfree payment details are unavailable")
        payment = successful[-1]
        payment_amount = self._amount_paise(payment.get("payment_amount", payment.get("order_amount")))
        payment_currency = str(payment.get("payment_currency", currency))
        resolved_payment_id = str(payment.get("cf_payment_id"))
        if payment_amount != amount_paise or payment_currency != currency:
            raise PaymentError("Cashfree payment amount or currency mismatch")
        return VerifiedPayment(resolved_payment_id, fetched_order_id, payment_amount, payment_currency, True)

    def verify_webhook_signature(self, raw: bytes, signature: str, timestamp: str = "", version: str = "") -> bool:
        if not signature or not timestamp or version != self.webhook_version:
            return False
        try:
            timestamp_ms = int(timestamp)
        except (TypeError, ValueError):
            return False
        if abs(time.time() - timestamp_ms / 1000) > self.webhook_tolerance_seconds:
            return False
        expected = base64.b64encode(
            hmac.new(self.webhook_secret.encode(), timestamp.encode() + raw, hashlib.sha256).digest()
        ).decode()
        return hmac.compare_digest(expected, signature)

    def parse_webhook(self, raw: bytes) -> ProviderWebhook:
        try:
            payload = json.loads(raw.decode("utf-8"))
            event_type = str(payload["type"])
            data = payload["data"]
            order = data["order"]
            payment = data["payment"]
            order_id = str(order["order_id"])
            payment_id = str(payment["cf_payment_id"])
            amount_paise = self._amount_paise(payment["payment_amount"])
            currency = str(payment["payment_currency"])
            settled = str(payment["payment_status"]) == "SUCCESS" and event_type == "PAYMENT_SUCCESS_WEBHOOK"
        except (KeyError, TypeError, ValueError, json.JSONDecodeError, PaymentError) as exc:
            raise PaymentError("Invalid Cashfree webhook payload") from exc
        return ProviderWebhook(
            event_id=f"{event_type}:{payment_id}",
            payment_id=payment_id,
            order_id=order_id,
            amount_paise=amount_paise,
            currency=currency,
            settled=settled,
            event_type=event_type,
        )


class TestPaymentProvider:
    """Deterministic adapter usable only with APP_ENV=test."""

    name = "test"
    __test__ = False

    def __init__(self, secret: str = "test-webhook-secret"):
        self.secret = secret
        self.orders: dict[str, tuple[int, str]] = {}

    def create_order(self, *, order_id: str, amount_paise: int, currency: str, **_: Any) -> ProviderOrder:
        provider_id = f"test_{order_id}"
        self.orders[provider_id] = (amount_paise, currency)
        return ProviderOrder(provider_id, self.name, amount_paise, currency, f"session_{provider_id}")

    def verify_payment(self, *, order_id: str, payment_id: str = "", signature: str = "") -> VerifiedPayment:
        expected = hmac.new(self.secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise PaymentError("Invalid payment signature")
        amount, currency = self.orders.get(order_id, (0, "INR"))
        return VerifiedPayment(payment_id, order_id, amount, currency, True)

    def verify_webhook_signature(self, raw: bytes, signature: str, timestamp: str = "", version: str = "") -> bool:
        del timestamp, version
        return hmac.compare_digest(hmac.new(self.secret.encode(), raw, hashlib.sha256).hexdigest(), signature)

    def parse_webhook(self, raw: bytes) -> ProviderWebhook:
        try:
            payload = json.loads(raw.decode())
            return ProviderWebhook(
                str(payload["event_id"]),
                str(payload["payment_id"]),
                str(payload["order_id"]),
                int(payload["amount_paise"]),
                str(payload["currency"]),
                bool(payload.get("settled", True)),
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise PaymentError("Invalid webhook event") from exc


def _now() -> datetime:
    return datetime.now(UTC)


class PaymentService:
    def __init__(self, client: Client, settings: Settings, provider: PaymentProvider | None = None):
        self.client = client
        self.settings = settings
        self.provider = provider or self._provider()
        self.obligations = FirestoreRepository(client, Collection.PAYMENT_OBLIGATIONS, PaymentObligationDocument)
        self.orders = FirestoreRepository(client, Collection.PAYMENT_ORDERS, PaymentOrderDocument)

    def _provider(self) -> PaymentProvider:
        if self.settings.payment_provider == "test" and self.settings.app_env == "test":
            return TestPaymentProvider(self.settings.cashfree_webhook_secret or "test-webhook-secret")
        if self.settings.payment_provider == "cashfree":
            return CashfreeProvider(
                self.settings.cashfree_client_id,
                self.settings.cashfree_client_secret,
                self.settings.cashfree_environment,
                self.settings.cashfree_webhook_secret,
                self.settings.cashfree_api_version,
                self.settings.cashfree_webhook_version,
                self.settings.cashfree_webhook_tolerance_seconds,
            )
        raise ProviderNotConfigured("Payment provider is not configured")

    def _ref(self, collection: Collection | SupportingCollection, document_id: str):
        return self.client.collection(collection.value).document(document_id)

    def _customer_details(self, user_id: str) -> dict[str, str]:
        user_snapshot = self._ref(Collection.USERS, user_id).get()
        participant_snapshot = self._ref(Collection.PARTICIPANTS, user_id).get()
        if not user_snapshot.exists or not participant_snapshot.exists:
            raise PaymentNotFound()
        user = user_snapshot.to_dict()
        participant = participant_snapshot.to_dict()
        phone = str(participant.get("contact_phone") or "").strip()
        if not phone:
            raise PaymentError("A participant contact number is required for payment")
        return {
            "customer_id": user_id,
            "customer_name": str(user.get("full_name") or "Participant"),
            "customer_email": str(user.get("email") or ""),
            "customer_phone": phone,
        }

    def _return_url(self, registration_id: str) -> str:
        if not self.settings.cors_origins:
            raise ProviderNotConfigured("Cashfree return URL is not configured")
        return f"{self.settings.cors_origins[0].rstrip('/')}/participant/registrations/{registration_id}/payment-result"

    def create_order(self, user_id: str, registration_id: str) -> PaymentOrderDocument:
        if not self.settings.payments_enabled:
            raise PaymentsDisabled("Online payments are temporarily unavailable. Please try again later.")
        reg = self._ref(Collection.REGISTRATIONS, registration_id).get()
        if not reg.exists or reg.to_dict().get("participant_user_id") != user_id:
            raise PaymentNotFound()
        data = reg.to_dict()
        obligation = cast(PaymentObligationDocument | None, self.obligations.get_by_id(data["payment_obligation_id"]))
        if obligation is None:
            raise PaymentNotFound()
        if obligation.status != PaymentStatus.PENDING:
            raise PaymentConflict("Payment obligation is not pending")
        local_id = obligation.id
        ref = self._ref(Collection.PAYMENT_ORDERS, local_id)
        existing = ref.get()
        if existing.exists:
            order = cast(PaymentOrderDocument, PaymentOrderDocument.from_firestore(existing.id, existing.to_dict()))
            if order.amount_paise != obligation.amount_paise:
                raise PaymentConflict("Payment order amount mismatch")
            return order
        customer_details = self._customer_details(user_id) if self.provider.name == "cashfree" else None
        return_url = self._return_url(registration_id) if self.provider.name == "cashfree" else None
        provider_order = self.provider.create_order(
            order_id=local_id,
            amount_paise=obligation.amount_paise,
            currency=obligation.currency,
            customer_details=customer_details,
            return_url=return_url,
        )
        timestamp = _now()
        order = PaymentOrderDocument(
            id=local_id,
            obligation_id=obligation.id,
            participant_user_id=user_id,
            provider=provider_order.provider,
            provider_order_id=provider_order.order_id,
            provider_session_id=provider_order.payment_session_id,
            amount_paise=obligation.amount_paise,
            currency=obligation.currency,
            status=PaymentOrderStatus.PAYMENT_PENDING,
            created_at=timestamp,
            updated_at=timestamp,
        )
        try:
            ref.create(order.to_firestore())
        except Exception:
            existing = ref.get()
            if existing.exists:
                return cast(PaymentOrderDocument, PaymentOrderDocument.from_firestore(existing.id, existing.to_dict()))
            raise
        return order

    def _settle(self, order: PaymentOrderDocument, amount_paise: int, currency: str, payment_id: str) -> None:
        if amount_paise != order.amount_paise or currency != order.currency:
            raise PaymentError("Payment amount or currency mismatch")
        if order.status == PaymentOrderStatus.PAID and order.provider_payment_id not in (None, payment_id):
            raise PaymentConflict("Payment order is already settled")
        obligation_ref = self._ref(Collection.PAYMENT_OBLIGATIONS, order.obligation_id)

        def work(tx):
            obligation_snapshot = next(tx.get(obligation_ref), None)
            if obligation_snapshot is None or not obligation_snapshot.exists:
                raise PaymentNotFound()
            obligation_data = obligation_snapshot.to_dict()
            registration_ref = self._ref(Collection.REGISTRATIONS, obligation_data["registration_id"])
            registration_snapshot = next(tx.get(registration_ref), None)
            if obligation_data.get("status") == PaymentStatus.PAID.value:
                return
            if order.amount_paise != obligation_data.get("amount_paise") or amount_paise != obligation_data.get("amount_paise"):
                raise PaymentError("Payment amount mismatch")
            self.settle_obligation(tx, obligation_ref, obligation_data, registration_ref, registration_snapshot)

        run_transaction(self.client, work)
        self._ref(Collection.PAYMENT_ORDERS, order.id).update({
            "status": PaymentOrderStatus.PAID.value,
            "provider_payment_id": payment_id,
            "updated_at": _now(),
            "version": order.version + 1,
        })

    @staticmethod
    def settlement_fields(amount_paise, timestamp):
        return ({"status": PaymentStatus.PAID, "amount_paid_paise": amount_paise, "updated_at": timestamp},
                {"status": RegistrationStatus.CONFIRMED, "updated_at": timestamp})

    def settle_new_on_spot(self, tx, registration, obligation, actor_user_id):
        """Stage desk settlement in the transaction creating the registration."""
        timestamp = _now()
        payment_fields, registration_fields = self.settlement_fields(obligation.amount_paise, timestamp)
        obligation = obligation.model_copy(update={**payment_fields, "version": obligation.version + 1})
        registration = registration.model_copy(update={**registration_fields, "version": registration.version + 1})
        order = PaymentOrderDocument(
            id=f"onspot:{obligation.id}", obligation_id=obligation.id,
            participant_user_id=obligation.participant_user_id, provider="ON_SPOT",
            provider_order_id=f"onspot_{obligation.id}",
            provider_payment_id=f"onspot_payment_{obligation.id}",
            amount_paise=obligation.amount_paise, currency=obligation.currency,
            status=PaymentOrderStatus.PAID, created_at=timestamp, updated_at=timestamp,
        )
        tx.create(self._ref(Collection.PAYMENT_ORDERS, order.id), order.to_firestore())
        tx.create(self._ref(Collection.AUDIT_LOGS, f"payment:{order.id}"), {
            "actor_user_id": actor_user_id, "action": "ON_SPOT_PAYMENT_SETTLE",
            "entity_type": "payment_obligation", "entity_id": obligation.id,
            "metadata": {"registration_id": registration.id, "amount_paise": obligation.amount_paise, "provider": "ON_SPOT"},
            "created_at": timestamp,
        })
        return registration, obligation

    @staticmethod
    def settle_obligation(tx, obligation_ref, obligation_data, registration_ref, registration_snapshot):
        """Shared full-obligation settlement for gateway, desk and verified UPI."""
        timestamp = _now()
        payment_fields, registration_fields = PaymentService.settlement_fields(obligation_data["amount_paise"], timestamp)
        tx.update(obligation_ref, {
            **payment_fields,
            "version": obligation_data.get("version", 1) + 1,
        })
        if registration_snapshot is not None and registration_snapshot.exists:
            tx.update(registration_ref, {
                **registration_fields,
                "version": registration_snapshot.to_dict().get("version", 1) + 1,
            })

    def verify(self, user_id: str, registration_id: str, payment_id: str = "", signature: str = ""):
        registration = self._ref(Collection.REGISTRATIONS, registration_id).get()
        if not registration.exists or registration.to_dict().get("participant_user_id") != user_id:
            raise PaymentNotFound()
        order = self.orders.get_by_id(registration.to_dict()["payment_obligation_id"])
        if order is None:
            raise PaymentNotFound()
        result = self.provider.verify_payment(order_id=order.provider_order_id, payment_id=payment_id, signature=signature)
        if result.order_id != order.provider_order_id:
            raise PaymentError("Payment order mismatch")
        if not result.settled:
            return self.obligations.get_by_id(order.obligation_id)
        self._settle(order, result.amount_paise, result.currency, result.payment_id)
        return self.obligations.get_by_id(order.obligation_id)

    def webhook(self, raw: bytes, signature: str, timestamp: str = "", version: str = "") -> bool:
        if not self.provider.verify_webhook_signature(raw, signature, timestamp, version):
            raise PaymentError("Invalid webhook signature")
        event = self.provider.parse_webhook(raw)
        claim = self._ref(SupportingCollection.PAYMENT_WEBHOOK_EVENTS, event.event_id)
        if claim.get().exists:
            return False
        order = self.orders.get_one_by_field("provider_order_id", event.order_id)
        if order is None:
            raise PaymentNotFound()
        if event.amount_paise != order.amount_paise or event.currency != order.currency:
            raise PaymentError("Payment amount or currency mismatch")
        if event.settled:
            verified = self.provider.verify_payment(order_id=order.provider_order_id, payment_id=event.payment_id)
            if not verified.settled:
                raise PaymentError("Cashfree payment is not settled")
            self._settle(order, verified.amount_paise, verified.currency, verified.payment_id)
        elif order.status != PaymentOrderStatus.PAID:
            self._ref(Collection.PAYMENT_ORDERS, order.id).update({
                "status": PaymentOrderStatus.FAILED.value,
                "updated_at": _now(),
                "version": order.version + 1,
            })
        try:
            claim.create({"event_id": event.event_id, "created_at": _now()})
        except AlreadyExists:
            return False
        return event.settled

    def on_spot(self, registration_id: str, amount_paise: int, actor_user_id: str | None = None):
        registration = self._ref(Collection.REGISTRATIONS, registration_id).get()
        if not registration.exists:
            raise PaymentNotFound()
        obligation = self.obligations.get_by_id(registration.to_dict()["payment_obligation_id"])
        if obligation is None:
            raise PaymentNotFound()
        if amount_paise != obligation.amount_paise:
            raise PaymentError("Desk payment must equal the outstanding obligation")
        if obligation.status == PaymentStatus.PAID:
            raise PaymentConflict("Payment obligation is already settled")
        order_ref = self._ref(Collection.PAYMENT_ORDERS, f"onspot:{obligation.id}")
        snapshot = order_ref.get()
        if snapshot.exists:
            order = PaymentOrderDocument.from_firestore(snapshot.id, snapshot.to_dict())
        else:
            timestamp = _now()
            order = PaymentOrderDocument(
                id=f"onspot:{obligation.id}",
                obligation_id=obligation.id,
                participant_user_id=obligation.participant_user_id,
                provider="ON_SPOT",
                provider_order_id=f"onspot_{obligation.id}",
                amount_paise=amount_paise,
                status=PaymentOrderStatus.PAYMENT_PENDING,
                created_at=timestamp,
                updated_at=timestamp,
            )
            order_ref.create(order.to_firestore())
        self._settle(order, amount_paise, obligation.currency, f"onspot_payment_{obligation.id}")
        settled = self.obligations.get_by_id(obligation.id)
        if settled is not None and actor_user_id is not None:
            self.client.collection(Collection.AUDIT_LOGS.value).document(f"payment:{order.id}").set({
                "actor_user_id": actor_user_id,
                "action": "ON_SPOT_PAYMENT_SETTLE",
                "entity_type": "payment_obligation",
                "entity_id": obligation.id,
                "metadata": {"registration_id": registration_id, "amount_paise": amount_paise, "provider": "ON_SPOT"},
                "created_at": _now(),
            })
        return settled
