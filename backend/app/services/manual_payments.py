"""Manual UPI verification using existing orders, obligations and settlement.

Proof bytes live in private Firestore documents (700 KiB maximum); they are never
returned by list/detail APIs. All access goes through authenticated API routes.
"""

import base64
import binascii
import io
from datetime import UTC, datetime
from uuid import uuid4

from PIL import Image, UnidentifiedImageError

from app.db.collections import Collection
from app.models.attendance import NotificationDocument, NotificationRecipientDocument
from app.models.registration import PaymentOrderDocument, PaymentOrderStatus
from app.repositories.transactions import run_transaction
from app.schemas.payments import PaymentSettingsInput
from app.services.admin import AdminService
from app.services.payments import (
    PaymentConflict,
    PaymentError,
    PaymentNotFound,
    PaymentService,
)

MAX_PROOF_BYTES = 700 * 1024


def decode_image(value: str) -> tuple[bytes, str]:
    try:
        header, encoded = value.split(",", 1)
        mime = {"data:image/png;base64": "image/png", "data:image/jpeg;base64": "image/jpeg"}[header]
        if len(encoded) > ((MAX_PROOF_BYTES + 2) // 3) * 4:
            raise ValueError()
        raw = base64.b64decode(encoded, validate=True)
        if not raw or len(raw) > MAX_PROOF_BYTES:
            raise ValueError()
        with Image.open(io.BytesIO(raw)) as image:
            if image.format != ("PNG" if mime == "image/png" else "JPEG") or image.width * image.height > 20_000_000:
                raise ValueError()
            image.verify()
        return raw, mime
    except (KeyError, ValueError, binascii.Error, OSError, UnidentifiedImageError, Image.DecompressionBombError) as error:
        raise PaymentError("Upload a valid PNG or JPEG, at most 700 KiB and 20 megapixels") from error


class ManualPaymentService:
    def __init__(self, client, settings):
        self.client = client
        self.settings = settings
        self.context = AdminService(client)

    def ref(self, collection, key):
        if not key or "/" in key or len(key) > 200:
            raise PaymentNotFound()
        return self.client.collection(collection.value).document(key)

    def payment_settings(self):
        snapshot = self.ref(Collection.PAYMENT_SETTINGS, "manual_upi").get()
        values = snapshot.to_dict() if snapshot.exists else PaymentSettingsInput().model_dump()
        return {**values, "manual_payment_enabled": self.settings.manual_payment_enabled}

    def save_settings(self, payload, actor):
        batch = self.client.batch()
        batch.set(self.ref(Collection.PAYMENT_SETTINGS, "manual_upi"), payload.model_dump())
        batch.create(self.ref(Collection.AUDIT_LOGS, uuid4().hex), {
            "actor_user_id": actor, "action": "MANUAL_PAYMENT_SETTINGS_UPDATED",
            "entity_type": "payment_settings", "entity_id": "manual_upi", "created_at": datetime.now(UTC),
        })
        batch.commit()
        return self.payment_settings()

    def registration(self, user_id, registration_id):
        snapshot = self.ref(Collection.REGISTRATIONS, registration_id).get()
        if not snapshot.exists or snapshot.to_dict().get("participant_user_id") != user_id:
            raise PaymentNotFound()
        return snapshot.to_dict()

    def current(self, user_id, registration_id):
        reg = self.registration(user_id, registration_id)
        obligation = self.ref(Collection.PAYMENT_OBLIGATIONS, reg["payment_obligation_id"]).get().to_dict()
        latest = obligation.get("manual_payment_id")
        order = self.ref(Collection.PAYMENT_ORDERS, latest).get().to_dict() if latest else None
        return {"settings": self.payment_settings(), "payment": self.public_order(latest, order) if order else None}

    @staticmethod
    def public_order(key, order):
        return {"id": key, **{field: order.get(field) for field in (
            "provider", "amount_paise", "status", "utr", "submitted_at", "verified_at", "verified_by", "rejection_reason", "receipt"
        )}, "has_screenshot": bool(order.get("proof_id"))}

    def effects(self, tx, key, actor, action, reg, message, timestamp, reason=""):
        tx.create(self.ref(Collection.AUDIT_LOGS, f"{key}:{action}"), {
            "actor_user_id": actor, "action": f"MANUAL_PAYMENT_{action}",
            "entity_type": "payment_order", "entity_id": key,
            "metadata": {"registration_number": reg["registration_number"], "reason": reason}, "created_at": timestamp,
        })
        nid = f"{key}:{action}"
        tx.create(self.ref(Collection.NOTIFICATIONS, nid), NotificationDocument(
            id=nid, notification_type=f"PAYMENT_{action}", title=f"Payment {action.lower()}",
            message=message, created_at=timestamp, updated_at=timestamp,
        ).to_firestore())
        recipient = f"{nid}:{reg['participant_user_id']}"
        tx.create(self.ref(Collection.NOTIFICATION_RECIPIENTS, recipient), NotificationRecipientDocument(
            id=recipient, notification_id=nid, user_id=reg["participant_user_id"], created_at=timestamp, updated_at=timestamp,
        ).to_firestore())

    def event_label(self, registration_id):
        return "; ".join(row["event_name"] + (f" ({row['team_name']})" if row["team_name"] else "")
                         for row in self.context._participation_rows(registration_id))

    def submit(self, user_id, registration_id, payload):
        if not self.settings.manual_payment_enabled:
            raise PaymentConflict("Manual payments are currently unavailable")
        reg = self.registration(user_id, registration_id)
        image = decode_image(payload.screenshot) if payload.screenshot else None
        label = self.event_label(registration_id)
        key = uuid4().hex
        timestamp = datetime.now(UTC)
        obligation_ref = self.ref(Collection.PAYMENT_OBLIGATIONS, reg["payment_obligation_id"])
        reg_ref = self.ref(Collection.REGISTRATIONS, registration_id)

        def work(tx):
            reg_snapshot = next(tx.get(reg_ref))
            obligation = next(tx.get(obligation_ref)).to_dict()
            if reg_snapshot.to_dict().get("participant_user_id") != user_id:
                raise PaymentNotFound()
            if obligation["status"] not in {"PENDING", "REJECTED"}:
                raise PaymentConflict("This obligation is already submitted or is no longer payable")
            amount = obligation["amount_paise"] - obligation.get("amount_paid_paise", 0)
            if amount <= 0:
                raise PaymentConflict("No payment is due")
            order = PaymentOrderDocument(
                id=key, obligation_id=obligation_ref.id, registration_id=registration_id,
                participant_user_id=user_id, provider="MANUAL_UPI", provider_order_id=key,
                amount_paise=amount, status=PaymentOrderStatus.PENDING_VERIFICATION,
                utr=payload.utr or None, proof_id=key if image else None,
                submitted_at=timestamp, created_at=timestamp, updated_at=timestamp,
            )
            tx.create(self.ref(Collection.PAYMENT_ORDERS, key), order.to_firestore())
            if image:
                tx.create(self.ref(Collection.PAYMENT_PROOFS, key), {
                    "owner_user_id": user_id, "bytes": image[0], "mime": image[1], "created_at": timestamp,
                })
            tx.update(obligation_ref, {"status": "PENDING_VERIFICATION", "manual_payment_id": key,
                                      "updated_at": timestamp, "version": obligation.get("version", 1) + 1})
            tx.update(reg_ref, {"status": "PENDING_PAYMENT", "updated_at": timestamp})
            self.effects(tx, key, user_id, "SUBMITTED", reg,
                         f"Your ₹{amount / 100:g} payment for {label} is waiting for verification.", timestamp)
        run_transaction(self.client, work)
        return self.current(user_id, registration_id)

    def proof(self, key, user_id, is_admin=False):
        order = self.ref(Collection.PAYMENT_ORDERS, key).get()
        if not order.exists or (not is_admin and order.to_dict().get("participant_user_id") != user_id):
            raise PaymentNotFound()
        proof_id = order.to_dict().get("proof_id")
        if not proof_id:
            raise PaymentNotFound()
        proof = self.ref(Collection.PAYMENT_PROOFS, proof_id).get()
        if not proof.exists:
            raise PaymentNotFound()
        return proof.to_dict()

    def list_reviews(self, after=None):
        rows = []
        query = self.client.collection(Collection.PAYMENT_ORDERS.value).where("status", "==", "PENDING_VERIFICATION").order_by("__name__")
        if after:
            cursor = self.ref(Collection.PAYMENT_ORDERS, after).get()
            if not cursor.exists: raise PaymentNotFound()
            query = query.start_after(cursor)
        for snapshot in query.limit(100).stream():
            order = snapshot.to_dict()
            if order.get("provider") != "MANUAL_UPI": continue
            reg = self.context._doc(Collection.REGISTRATIONS, order["registration_id"])
            user = self.context._user(order["participant_user_id"])
            profile = self.context._doc(Collection.PARTICIPANTS, order["participant_user_id"])
            obligation = self.context._doc(Collection.PAYMENT_OBLIGATIONS, order["obligation_id"])
            rows.append({**self.public_order(snapshot.id, order),
                         "participant_name": user.get("full_name", ""), "email": user.get("email", ""),
                         **{field: profile.get(field, "") for field in ("college", "department", "course", "student_id", "contact_phone")},
                         "registration_number": reg.get("registration_number", ""), "registration_status": reg.get("status", ""),
                         "amount_due_paise": obligation["amount_paise"] - obligation.get("amount_paid_paise", 0),
                         "events": self.context._participation_rows(order["registration_id"])})
        return rows

    def review(self, key, actor, payload):
        order_ref = self.ref(Collection.PAYMENT_ORDERS, key)
        initial = order_ref.get()
        if not initial.exists or initial.to_dict().get("provider") != "MANUAL_UPI":
            raise PaymentNotFound()
        initial_data = initial.to_dict()
        registration_id = initial_data["registration_id"]
        label = self.event_label(registration_id)
        events = self.context._participation_rows(registration_id)
        user = self.context._user(initial_data["participant_user_id"])
        profile = self.context._doc(Collection.PARTICIPANTS, initial_data["participant_user_id"])
        timestamp = datetime.now(UTC)

        def work(tx):
            order = next(tx.get(order_ref)).to_dict()
            if order["status"] == "PAID" and payload.action == "APPROVE":
                return
            if order["status"] != "PENDING_VERIFICATION":
                raise PaymentConflict("Payment is no longer pending verification")
            obligation_ref = self.ref(Collection.PAYMENT_OBLIGATIONS, order["obligation_id"])
            obligation = next(tx.get(obligation_ref)).to_dict()
            reg_ref = self.ref(Collection.REGISTRATIONS, registration_id)
            reg_snapshot = next(tx.get(reg_ref))
            reg = reg_snapshot.to_dict()
            if obligation["status"] != "PENDING_VERIFICATION" or obligation.get("manual_payment_id") != key:
                raise PaymentConflict("Payment obligation has changed")
            if order["amount_paise"] != obligation["amount_paise"] - obligation.get("amount_paid_paise", 0):
                raise PaymentConflict("Payment amount no longer matches the amount due")
            approved = payload.action == "APPROVE"
            action = "APPROVED" if approved else "REJECTED"
            receipt = None
            if approved:
                receipt = {"receipt_number": f"RCPT-{reg['registration_number']}",
                           "participant_name": user.get("full_name", ""), "college": profile.get("college", ""),
                           "registration_number": reg["registration_number"], "events": events,
                           "payment_method": "Manual UPI", "utr": order.get("utr"),
                           "amount_paise": order["amount_paise"], "payment_date": timestamp}
                PaymentService.settle_obligation(tx, obligation_ref, obligation, reg_ref, reg_snapshot)
            else:
                tx.update(obligation_ref, {"status": "REJECTED", "updated_at": timestamp, "version": obligation.get("version", 1) + 1})
            tx.update(order_ref, {"status": "PAID" if approved else "REJECTED", "verified_at": timestamp,
                                  "verified_by": actor, "rejection_reason": payload.reason if not approved else None,
                                  "receipt": receipt, "updated_at": timestamp, "version": order.get("version", 1) + 1})
            message = (f"Your ₹{order['amount_paise'] / 100:g} payment for {label} has been approved." if approved
                       else f"Your payment for {label} was rejected. Reason: {payload.reason}")
            self.effects(tx, key, actor, action, reg, message, timestamp, payload.reason)
        run_transaction(self.client, work)
        return self.public_order(key, order_ref.get().to_dict())
