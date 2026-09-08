"""Payment orchestration. Provider adapters are isolated from Firestore workflows."""
import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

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


class PaymentError(ValueError): pass
CHARGE_PAISE = 20_000
class ProviderNotConfigured(PaymentError): pass
class PaymentConflict(PaymentError): pass
class PaymentNotFound(LookupError): pass
@dataclass(frozen=True)
class ProviderOrder: order_id: str; provider: str; amount_paise: int; currency: str
@dataclass(frozen=True)
class VerifiedPayment: payment_id: str; order_id: str; amount_paise: int; currency: str; settled: bool
@dataclass(frozen=True)
class ProviderWebhook: event_id: str; payment_id: str; order_id: str; amount_paise: int; currency: str; settled: bool
class PaymentProvider(Protocol):
    name: str
    def create_order(self, *, order_id: str, amount_paise: int, currency: str) -> ProviderOrder: ...
    def verify_payment(self, *, order_id: str, payment_id: str, signature: str) -> VerifiedPayment: ...
    def verify_webhook_signature(self, raw: bytes, signature: str) -> bool: ...
    def parse_webhook(self, raw: bytes) -> ProviderWebhook: ...


class UnconfiguredPaymentProvider:
    """Provider placeholder that keeps manual settlement available without faking online payments."""

    name = "unconfigured"

    def create_order(self, *, order_id: str, amount_paise: int, currency: str) -> ProviderOrder:
        raise ProviderNotConfigured("Payment provider is not configured")

    def verify_payment(self, *, order_id: str, payment_id: str, signature: str) -> VerifiedPayment:
        raise ProviderNotConfigured("Payment provider is not configured")

    def verify_webhook_signature(self, raw: bytes, signature: str) -> bool:
        raise ProviderNotConfigured("Payment provider is not configured")

    def parse_webhook(self, raw: bytes) -> ProviderWebhook:
        raise ProviderNotConfigured("Payment provider is not configured")


class RazorpayProvider:
    """Server-side Razorpay adapter; it never exposes credentials to callers."""
    name = "razorpay"

    def __init__(self, key_id: str | None, key_secret: str | None, webhook_secret: str | None, client=None):
        if not key_id or not key_secret or not webhook_secret:
            raise ProviderNotConfigured("Razorpay configuration is incomplete")
        if client is None:
            try:
                import razorpay
            except ImportError as exc:
                raise ProviderNotConfigured("Razorpay SDK is unavailable") from exc
            client = razorpay.Client(auth=(key_id, key_secret))
        self.client = client
        self.webhook_secret = webhook_secret

    def create_order(self, *, order_id: str, amount_paise: int, currency: str) -> ProviderOrder:
        try:
            response = self.client.order.create({"amount": amount_paise, "currency": currency, "receipt": order_id})
            provider_order_id = str(response["id"])
            returned_amount = int(response["amount"])
            returned_currency = str(response["currency"])
        except (KeyError, TypeError, ValueError) as exc:
            raise PaymentError("Razorpay returned an invalid order response") from exc
        except Exception as exc:
            raise PaymentError("Razorpay order creation failed") from exc
        if returned_amount != amount_paise or returned_currency != currency:
            raise PaymentError("Razorpay order amount or currency mismatch")
        return ProviderOrder(provider_order_id, self.name, returned_amount, returned_currency)

    def verify_payment(self, *, order_id: str, payment_id: str, signature: str) -> VerifiedPayment:
        try:
            self.client.utility.verify_payment_signature(
                {
                    "razorpay_order_id": order_id,
                    "razorpay_payment_id": payment_id,
                    "razorpay_signature": signature,
                }
            )
        except Exception as exc:
            raise PaymentError("Invalid payment signature") from exc
        try:
            payment = self.client.payment.fetch(payment_id)
            fetched_order_id = str(payment["order_id"])
            amount_paise = int(payment["amount"])
            currency = str(payment["currency"])
            settled = str(payment.get("status", "")).lower() == "captured"
        except (KeyError, TypeError, ValueError) as exc:
            raise PaymentError("Razorpay returned an invalid payment response") from exc
        except Exception as exc:
            raise PaymentError("Razorpay payment verification failed") from exc
        if fetched_order_id != order_id:
            raise PaymentError("Payment order mismatch")
        return VerifiedPayment(payment_id, fetched_order_id, amount_paise, currency, settled)

    def verify_webhook_signature(self, raw: bytes, signature: str) -> bool:
        try:
            self.client.utility.verify_webhook_signature(raw.decode("utf-8"), signature, self.webhook_secret)
        except Exception:  # noqa: BLE001 - provider signature failures are intentionally generic
            return False
        return True

    def parse_webhook(self, raw: bytes) -> ProviderWebhook:
        try:
            payload = json.loads(raw.decode("utf-8"))
            payment = payload["payload"]["payment"]["entity"]
            event_id = str(payload["id"])
            payment_id = str(payment["id"])
            order_id = str(payment["order_id"])
            amount_paise = int(payment["amount"])
            currency = str(payment["currency"])
            settled = str(payload.get("event", "")) == "payment.captured" and str(payment.get("status", "")).lower() == "captured"
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise PaymentError("Invalid Razorpay webhook payload") from exc
        return ProviderWebhook(event_id, payment_id, order_id, amount_paise, currency, settled)

class TestPaymentProvider:
    """Deterministic adapter usable only with APP_ENV=test; never a production fallback."""
    name="test"
    __test__ = False
    def __init__(self, secret="test-webhook-secret"): self.secret=secret; self.orders={}
    def create_order(self, *, order_id, amount_paise, currency): self.orders[f"test_{order_id}"]=(amount_paise,currency); return ProviderOrder(order_id=f"test_{order_id}",provider=self.name,amount_paise=amount_paise,currency=currency)
    def verify_payment(self, *, order_id, payment_id, signature):
        expected=hmac.new(self.secret.encode(),f"{order_id}|{payment_id}".encode(),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected,signature): raise PaymentError("Invalid payment signature")
        amount,currency=self.orders.get(order_id,(0,"INR")); return VerifiedPayment(payment_id=payment_id,order_id=order_id,amount_paise=amount,currency=currency,settled=True)
    def verify_webhook_signature(self, raw, signature): return hmac.compare_digest(hmac.new(self.secret.encode(),raw,hashlib.sha256).hexdigest(),signature)
    def parse_webhook(self, raw):
        try:
            payload=json.loads(raw.decode())
            return ProviderWebhook(str(payload["event_id"]),str(payload["payment_id"]),str(payload["order_id"]),int(payload["amount_paise"]),str(payload["currency"]),bool(payload.get("settled",True)))
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc: raise PaymentError("Invalid webhook event") from exc

def _now(): return datetime.now(UTC)
class PaymentService:
    def __init__(self, client:Client, settings:Settings, provider:PaymentProvider|None=None):
        self.client=client; self.settings=settings; self.provider=provider or self._provider()
        self.obligations=FirestoreRepository(client,Collection.PAYMENT_OBLIGATIONS,PaymentObligationDocument)
        self.orders=FirestoreRepository(client,Collection.PAYMENT_ORDERS,PaymentOrderDocument)
    def _provider(self):
        if self.settings.payment_provider=="test" and self.settings.app_env=="test": return TestPaymentProvider(self.settings.payment_webhook_secret or "test-webhook-secret")
        if self.settings.payment_provider=="razorpay": return RazorpayProvider(self.settings.razorpay_key_id,self.settings.razorpay_key_secret,self.settings.payment_webhook_secret)
        raise ProviderNotConfigured("Payment provider is not configured")
    def _ref(self,c,id): return self.client.collection(c.value).document(id)
    def create_order(self,user_id,registration_id):
        reg=self._ref(Collection.REGISTRATIONS,registration_id).get()
        if not reg.exists or reg.to_dict().get("participant_user_id")!=user_id: raise PaymentNotFound()
        data=reg.to_dict(); obligation=self.obligations.get_by_id(data["payment_obligation_id"])
        if obligation is None: raise PaymentNotFound()
        if obligation.status!=PaymentStatus.PENDING: raise PaymentConflict("Payment obligation is not pending")
        local_id=obligation.id; ref=self._ref(Collection.PAYMENT_ORDERS,local_id); existing=ref.get()
        if existing.exists:
            order=PaymentOrderDocument.from_firestore(existing.id,existing.to_dict())
            if order.amount_paise!=obligation.amount_paise: raise PaymentConflict("Payment order amount mismatch")
            return order
        provider_order=self.provider.create_order(order_id=local_id,amount_paise=obligation.amount_paise,currency=obligation.currency)
        t=_now(); order=PaymentOrderDocument(id=local_id,obligation_id=obligation.id,participant_user_id=user_id,provider=provider_order.provider,provider_order_id=provider_order.order_id,amount_paise=obligation.amount_paise,currency=obligation.currency,status=PaymentOrderStatus.PAYMENT_PENDING,created_at=t,updated_at=t)
        try: ref.create(order.to_firestore())
        except Exception:
            existing=ref.get()
            if existing.exists:return PaymentOrderDocument.from_firestore(existing.id,existing.to_dict())
            raise
        return order
    def _settle(self,order:PaymentOrderDocument,amount_paise:int,currency:str,payment_id:str):
        if amount_paise != order.amount_paise or currency!=order.currency: raise PaymentError("Payment amount or currency mismatch")
        if order.status==PaymentOrderStatus.PAID and order.provider_payment_id not in (None,payment_id): raise PaymentConflict("Payment order is already settled")
        obligation_ref=self._ref(Collection.PAYMENT_OBLIGATIONS,order.obligation_id)
        def work(tx):
            ob=next(tx.get(obligation_ref),None)
            if ob is None or not ob.exists: raise PaymentNotFound()
            od=ob.to_dict(); reg_ref=self._ref(Collection.REGISTRATIONS,od["registration_id"]); reg=next(tx.get(reg_ref),None)
            if od.get("status")==PaymentStatus.PAID.value: return
            if order.amount_paise!=od.get("amount_paise") or amount_paise != od.get("amount_paise"): raise PaymentError("Payment amount mismatch")
            tx.update(obligation_ref,{"status":PaymentStatus.PAID.value,"amount_paid_paise":od.get("amount_paise"),"updated_at":_now(),"version":od.get("version",1)+1})
            if reg is not None and reg.exists: tx.update(reg_ref,{"status":RegistrationStatus.CONFIRMED.value,"updated_at":_now(),"version":reg.to_dict().get("version",1)+1})
        run_transaction(self.client,work)
        ref=self._ref(Collection.PAYMENT_ORDERS,order.id); ref.update({"status":PaymentOrderStatus.PAID.value,"provider_payment_id":payment_id,"updated_at":_now(),"version":order.version+1})
    def verify(self,user_id,registration_id,payment_id,signature):
        reg=self._ref(Collection.REGISTRATIONS,registration_id).get()
        if not reg.exists or reg.to_dict().get("participant_user_id")!=user_id: raise PaymentNotFound()
        order=self.orders.get_by_id(reg.to_dict()["payment_obligation_id"])
        if order is None: raise PaymentNotFound()
        result=self.provider.verify_payment(order_id=order.provider_order_id,payment_id=payment_id,signature=signature)
        if result.order_id!=order.provider_order_id or not result.settled: raise PaymentError("Payment is not settled")
        self._settle(order,result.amount_paise,result.currency,result.payment_id); return self.obligations.get_by_id(order.obligation_id)
    def webhook(self,raw:bytes,signature:str):
        if not self.provider.verify_webhook_signature(raw,signature): raise PaymentError("Invalid webhook signature")
        event=self.provider.parse_webhook(raw)
        event_id=event.event_id
        claim=self._ref(SupportingCollection.PAYMENT_WEBHOOK_EVENTS,event_id)
        if claim.get().exists:return False
        order=self.orders.get_one_by_field("provider_order_id",event.order_id)
        if order is None: raise PaymentNotFound()
        if not event.settled: raise PaymentError("Webhook payment is not settled")
        self._settle(order,event.amount_paise,event.currency,event.payment_id)
        try: claim.create({"event_id":event_id,"created_at":_now()})
        except AlreadyExists: return False
        return True
    def on_spot(self,registration_id:str,amount_paise:int,actor_user_id:str|None=None):
        reg=self._ref(Collection.REGISTRATIONS,registration_id).get()
        if not reg.exists: raise PaymentNotFound()
        obligation=self.obligations.get_by_id(reg.to_dict()["payment_obligation_id"])
        if obligation is None: raise PaymentNotFound()
        if amount_paise!=obligation.amount_paise: raise PaymentError("Desk payment must equal the outstanding obligation")
        if obligation.status==PaymentStatus.PAID: raise PaymentConflict("Payment obligation is already settled")
        order_ref=self._ref(Collection.PAYMENT_ORDERS,f"onspot:{obligation.id}"); snap=order_ref.get()
        if snap.exists: order=PaymentOrderDocument.from_firestore(snap.id,snap.to_dict())
        else:
            t=_now(); order=PaymentOrderDocument(id=f"onspot:{obligation.id}",obligation_id=obligation.id,participant_user_id=obligation.participant_user_id,provider="ON_SPOT",provider_order_id=f"onspot_{obligation.id}",amount_paise=amount_paise,status=PaymentOrderStatus.PAYMENT_PENDING,created_at=t,updated_at=t); order_ref.create(order.to_firestore())
        self._settle(order,amount_paise,obligation.currency,f"onspot_payment_{obligation.id}")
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
