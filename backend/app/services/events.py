"""Phase 3 event, category, venue and schedule use cases."""
from datetime import UTC, datetime
from uuid import uuid4

from google.cloud.firestore_v1 import Client
from pydantic import ValidationError

from app.core.pricing import EVENT_FEE_PAISE
from app.db.collections import Collection, SupportingCollection
from app.models.document import validate_document_id
from app.models.events import (
    EventCategoryDocument,
    EventDocument,
    EventStatus,
    ScheduleDocument,
    VenueDocument,
)
from app.repositories.firestore import FirestoreRepository
from app.repositories.transactions import run_transaction
from app.services.auth import claim_id

BYTE_KNIGHT_CODE = "BYTE-KNIGHT"

class EventConflictError(ValueError): pass
class EventNotFoundError(LookupError): pass
class EventValidationError(ValueError): pass

def _now(): return datetime.now(UTC)
def _norm(value: str) -> str: return " ".join(value.strip().split()).casefold()

class EventService:
    def __init__(self, client: Client):
        self.client = client
        self.categories = FirestoreRepository(client, Collection.EVENT_CATEGORIES, EventCategoryDocument)
        self.events = FirestoreRepository(client, Collection.EVENTS, EventDocument)
        self.venues = FirestoreRepository(client, Collection.VENUES, VenueDocument)
        self.schedules = FirestoreRepository(client, Collection.SCHEDULES, ScheduleDocument)

    def _claim(self, namespace: str, value: str):
        return self.client.collection(SupportingCollection.UNIQUE_CLAIMS.value).document(claim_id(namespace, value))

    def create_category(self, name: str, description: str | None = None) -> EventCategoryDocument:
        normalized = _norm(name); now = _now(); ident = uuid4().hex
        doc = EventCategoryDocument(id=ident, name=name.strip(), normalized_name=normalized, description=description, created_at=now, updated_at=now)
        ref, target = self._claim("event-category", normalized), self.client.collection(Collection.EVENT_CATEGORIES.value).document(ident)
        def work(tx):
            snapshot = next(tx.get(ref), None)
            if snapshot is not None and snapshot.exists: raise EventConflictError("Category already exists")
            tx.create(ref, {"namespace":"event-category","normalized_value":normalized,"target_id":ident,"created_at":now})
            tx.create(target, doc.to_firestore())
        run_transaction(self.client, work); return doc

    def list_categories(self, limit=25, cursor=None): return self.categories.bounded_list(limit=limit, cursor=cursor)
    def update_category(self, ident: str, data: dict) -> EventCategoryDocument:
        old = self.categories.get_by_id(ident)
        if old is None: raise EventNotFoundError()
        merged = old.model_dump(); merged.update(data); merged["normalized_name"] = _norm(merged["name"]); merged["updated_at"] = _now(); merged["version"] = old.version + 1
        doc = EventCategoryDocument.model_validate(merged)
        self.client.collection(Collection.EVENT_CATEGORIES.value).document(ident).set(doc.to_firestore()); return doc

    def create_event(self, data: dict) -> EventDocument:
        data = {**data, "fee_paise": data.get("fee_paise", EVENT_FEE_PAISE), "code": data["code"].strip().upper()}
        category = self.categories.get_by_id(data["category_id"])
        if category is None or not category.is_active: raise EventValidationError("Active category is required")
        now = _now(); ident = uuid4().hex
        doc = EventDocument(id=ident, created_at=now, updated_at=now, **data)
        ref, target = self._claim("event-code", doc.code), self.client.collection(Collection.EVENTS.value).document(ident)
        def work(tx):
            snapshot = next(tx.get(ref), None)
            if snapshot is not None and snapshot.exists: raise EventConflictError("Event code already exists")
            tx.create(ref, {"namespace":"event-code","normalized_value":doc.code,"target_id":ident,"created_at":now})
            tx.create(target, doc.to_firestore())
        run_transaction(self.client, work); return doc

    def get_event(self, event_id: str): return self.events.get_by_id(event_id)
    def list_admin_events(self, limit=25, cursor=None): return self.events.bounded_list(limit=limit, cursor=cursor)
    def list_public_events(self, limit=25, cursor=None):
        return self.events.bounded_filtered_list(filters=(("is_active", True),("is_published", True),("status", EventStatus.OPEN.value)), limit=limit, cursor=cursor, order_by="code")
    def get_public_event(self, code: str):
        normalized = code.strip().upper(); claim = self._claim("event-code", normalized).get()
        if not claim.exists: return None
        target = self.get_event(claim.to_dict().get("target_id", ""))
        if target is None or not (target.is_active and target.is_published and target.status == EventStatus.OPEN): return None
        return target

    def update_event(self, event_id: str, data: dict) -> EventDocument:
        try: validate_document_id(event_id)
        except ValueError: raise EventNotFoundError() from None
        ref = self.client.collection(Collection.EVENTS.value).document(event_id)

        def work(tx):
            snapshot = next(tx.get(ref), None)
            if snapshot is None or not snapshot.exists: raise EventNotFoundError()
            existing = EventDocument.from_firestore(snapshot.id, snapshot.to_dict())
            merged = existing.model_dump()
            merged.update(data)
            merged.update(updated_at=_now(), version=existing.version + 1)
            try:
                doc = EventDocument.model_validate(merged)
            except ValidationError:
                raise EventValidationError("Invalid event fields or team bounds") from None
            if not doc.category_id or "/" in doc.category_id:
                raise EventValidationError("Active category is required")
            category_ref = self.client.collection(Collection.EVENT_CATEGORIES.value).document(doc.category_id)
            category = next(tx.get(category_ref), None)
            if category is None or not category.exists or not (category.to_dict() or {}).get("is_active", True):
                raise EventValidationError("Active category is required")
            old_claim = self._claim("event-code", existing.code)
            new_claim = self._claim("event-code", doc.code)
            if doc.code != existing.code:
                claim = next(tx.get(new_claim), None)
                if claim is not None and claim.exists:
                    raise EventConflictError("Event code already exists")
                tx.create(new_claim, {"namespace": "event-code", "normalized_value": doc.code, "target_id": event_id, "created_at": doc.created_at})
                tx.delete(old_claim)
            stored = doc.to_firestore()
            tx.update(ref, {key: stored[key] for key in {*data, "updated_at", "version"}})
            return doc

        return run_transaction(self.client, work)

    def set_event_status(self, event_id: str, status: EventStatus) -> EventDocument:
        return self.update_event(event_id, {"status": status, "is_active": status != EventStatus.INACTIVE})

    def create_venue(self, data: dict) -> VenueDocument:
        normalized = _norm(data["name"]); now = _now(); ident = uuid4().hex
        doc = VenueDocument(id=ident, normalized_name=normalized, name=data["name"].strip(), description=data.get("description"), capacity=data.get("capacity"), is_active=data.get("is_active", True), created_at=now, updated_at=now)
        ref, target = self._claim("venue-name", normalized), self.client.collection(Collection.VENUES.value).document(ident)
        def work(tx):
            snapshot = next(tx.get(ref), None)
            if snapshot is not None and snapshot.exists: raise EventConflictError("Venue already exists")
            tx.create(ref, {"namespace":"venue-name","normalized_value":normalized,"target_id":ident,"created_at":now}); tx.create(target, doc.to_firestore())
        run_transaction(self.client, work); return doc
    def list_venues(self, limit=25, cursor=None): return self.venues.bounded_list(limit=limit, cursor=cursor)
    def get_venue(self, ident): return self.venues.get_by_id(ident)
    def update_venue(self, ident, data):
        old = self.get_venue(ident)
        if old is None: raise EventNotFoundError()
        merged = old.model_dump(); merged.update(data); merged["normalized_name"] = _norm(merged["name"]); merged["updated_at"] = _now(); merged["version"] = old.version + 1
        doc = VenueDocument.model_validate(merged)
        ref = self.client.collection(Collection.VENUES.value).document(ident)
        old_claim = self._claim("venue-name", old.normalized_name)
        new_claim = self._claim("venue-name", doc.normalized_name)
        if doc.normalized_name == old.normalized_name:
            ref.set(doc.to_firestore())
            return doc
        def work(tx):
            snapshot = next(tx.get(new_claim), None)
            if snapshot is not None and snapshot.exists:
                target_id = (snapshot.to_dict() or {}).get("target_id")
                if target_id != ident: raise EventConflictError("Venue already exists")
            tx.create(new_claim, {"namespace":"venue-name", "normalized_value":doc.normalized_name, "target_id":ident, "created_at":doc.created_at})
            tx.set(ref, doc.to_firestore())
            tx.delete(old_claim)
        run_transaction(self.client, work)
        return doc

    def create_schedule(self, data: dict) -> ScheduleDocument:
        if self.get_event(data["event_id"]) is None or self.get_venue(data["venue_id"]) is None: raise EventValidationError("Referenced event and venue are required")
        if data["start_time"] >= data["end_time"]: raise EventValidationError("Schedule start_time must precede end_time")
        now = _now(); doc = ScheduleDocument(id=uuid4().hex, created_at=now, updated_at=now, **data)
        self.client.collection(Collection.SCHEDULES.value).document(doc.id).create(doc.to_firestore()); return doc
    def list_schedules(self, *, public=False, limit=25, cursor=None):
        if public: return self.schedules.bounded_filtered_list(filters=(("is_published", True),), limit=limit, cursor=cursor, order_by="event_date")
        return self.schedules.bounded_list(limit=limit, cursor=cursor)
    def get_schedule(self, ident): return self.schedules.get_by_id(ident)
    def update_schedule(self, ident, data):
        old = self.get_schedule(ident)
        if old is None: raise EventNotFoundError()
        merged = old.model_dump(); merged.update(data); merged["updated_at"] = _now(); merged["version"] = old.version + 1
        if self.get_event(merged["event_id"]) is None or self.get_venue(merged["venue_id"]) is None: raise EventValidationError("Referenced event and venue are required")
        if merged["start_time"] >= merged["end_time"]: raise EventValidationError("Schedule start_time must precede end_time")
        doc = ScheduleDocument.model_validate(merged); self.client.collection(Collection.SCHEDULES.value).document(ident).set(doc.to_firestore()); return doc
