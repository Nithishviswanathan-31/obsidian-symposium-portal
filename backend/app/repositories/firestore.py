"""Generic typed Firestore primitives. No role decisions or business workflows."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, TypeVar

from google.api_core.exceptions import AlreadyExists, Conflict
from google.cloud.firestore_v1 import Client
from google.cloud.firestore_v1.base_query import FieldFilter

from app.db.collections import Collection, SupportingCollection
from app.db.errors import RepositoryConflictError
from app.models.document import MutableDocument, validate_document_id
from app.repositories.pagination import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    Page,
    decode_cursor,
    encode_cursor,
    query_fingerprint,
    validate_limit,
)
from app.repositories.transactions import run_transaction

T = TypeVar("T", bound=MutableDocument)
REQUEST_TIMEOUT = 5.0
MAX_BATCH_WRITES = 100


def validate_filter(field: str | None, value: object) -> None:
    if field is None:
        if value is not None:
            raise ValueError("A filter value requires a field")
        return
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", field):
        raise ValueError("Filter must be a single document field")
    if value is not None and type(value) not in (str, int, bool):
        raise ValueError("Equality filter values must be scalar strings, integers, booleans or null")


@dataclass(frozen=True)
class BatchWrite[T: MutableDocument]:
    operation: Literal["create", "replace"]
    document: T


class FirestoreRepository[T: MutableDocument]:
    def __init__(
        self, client: Client, collection: Collection | SupportingCollection, model: type[T],
    ) -> None:
        if not isinstance(collection, (Collection, SupportingCollection)):
            raise TypeError("Collection must come from centralized definitions")
        self._client = client
        self._collection = client.collection(collection.value)
        self._name = collection.value
        self._model = model

    def _decode(self, snapshot) -> T | None:
        if not snapshot.exists:
            return None
        return self._model.from_firestore(snapshot.id, snapshot.to_dict())

    def get_by_id(self, document_id: str) -> T | None:
        reference = self._collection.document(validate_document_id(document_id))
        return self._decode(reference.get(retry=None, timeout=REQUEST_TIMEOUT))

    def get_one_by_field(self, field: str, value: object) -> T | None:
        validate_filter(field, value)
        if field is None:
            raise ValueError("A field is required")
        snapshots = self._collection.where(filter=FieldFilter(field, "==", value)).limit(2).get(
            retry=None, timeout=REQUEST_TIMEOUT
        )
        if len(snapshots) > 1:
            raise RepositoryConflictError("Expected a unique field match; use a deterministic claim for uniqueness")
        return self._decode(snapshots[0]) if snapshots else None

    def bounded_list(
        self, *, limit: int = DEFAULT_LIMIT, cursor: str | None = None,
        field: str | None = None, value: object = None,
    ) -> Page[T]:
        """Ascending document-ID order, optionally one equality filter; no offsets.

        A full page has a continuation cursor even if the next page is empty.
        No extra lookahead read is made. Cursor positions survive deletion of a row.
        """
        validate_limit(limit)
        validate_filter(field, value)
        fingerprint = query_fingerprint(self._name, field, value)
        query = self._collection.order_by("__name__")
        if field is not None:
            query = query.where(filter=FieldFilter(field, "==", value))
        if cursor is not None:
            last_id = decode_cursor(cursor, fingerprint)
            query = query.start_after({"__name__": self._collection.document(last_id)})
        snapshots = query.limit(limit).get(retry=None, timeout=REQUEST_TIMEOUT)
        items = tuple(self._decode(snapshot) for snapshot in snapshots)
        next_cursor = encode_cursor(snapshots[-1].id, fingerprint) if len(snapshots) == limit else None
        return Page(items=items, next_cursor=next_cursor)  # type: ignore[arg-type]

    def bounded_filtered_list(
        self, *, filters: Sequence[tuple[str, object]] = (), limit: int = DEFAULT_LIMIT,
        cursor: str | None = None, order_by: str = "__name__",
    ) -> Page[T]:
        """Bounded cursor query for a small, explicit set of equality filters."""
        validate_limit(limit)
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*|__name__", order_by):
            raise ValueError("Invalid order field")
        normalized = tuple(filters)
        for field, value in normalized:
            validate_filter(field, value)
            if field is None:
                raise ValueError("Filter field is required")
        fingerprint = query_fingerprint(self._name, str(normalized), order_by)
        query = self._collection  # type: ignore[assignment]
        for field, value in normalized:
            query = query.where(filter=FieldFilter(field, "==", value))
        query = query.order_by(order_by)
        if cursor is not None:
            last_id = decode_cursor(cursor, fingerprint)
            query = query.start_after({order_by: self._collection.document(last_id) if order_by == "__name__" else last_id})
        snapshots = query.limit(limit).get(retry=None, timeout=REQUEST_TIMEOUT)
        items = tuple(self._decode(snapshot) for snapshot in snapshots)
        next_cursor = encode_cursor(snapshots[-1].id, fingerprint) if len(snapshots) == limit else None
        return Page(items=items, next_cursor=next_cursor)  # type: ignore[arg-type]

    def batch_get(self, document_ids: Sequence[str]) -> tuple[T | None, ...]:
        if isinstance(document_ids, (str, bytes)) or not isinstance(document_ids, Sequence):
            raise ValueError("Batch IDs must be a bounded sequence")  # noqa: TRY004
        if not 1 <= len(document_ids) <= MAX_LIMIT:
            raise ValueError("Batch get requires between 1 and 100 IDs")
        ids = [validate_document_id(item) for item in document_ids]
        if len(set(ids)) != len(ids):
            raise ValueError("Batch get IDs must be unique")
        references = [self._collection.document(item) for item in ids]
        snapshots = self._client.get_all(references, retry=None, timeout=REQUEST_TIMEOUT)
        by_id = {snapshot.id: self._decode(snapshot) for snapshot in snapshots}
        return tuple(by_id.get(item) for item in ids)

    def batch_write(self, writes: Sequence[BatchWrite[T]]) -> None:
        """Atomically create or replace 1–100 explicit documents. No delete/collection wipe.

        Replace is a full upsert, not optimistic update; use a transaction when reading
        version or preserving existing fields is required. No automatic commit retry.
        """
        if isinstance(writes, (str, bytes)) or not isinstance(writes, Sequence):
            raise TypeError("Batch writes must be a bounded sequence")
        if not 1 <= len(writes) <= MAX_BATCH_WRITES:
            raise ValueError("Batch write requires between 1 and 100 operations")
        prepared = []
        seen = set()
        for write in writes:
            if not isinstance(write, BatchWrite) or write.operation not in {"create", "replace"}:
                raise ValueError("Batch supports create and replace operations only")
            if not isinstance(write.document, self._model):
                raise TypeError("Batch document does not match the repository model")
            # Revalidate at the write boundary in case a caller mutated a model.
            document = self._model.model_validate(write.document.model_dump())
            if document.id in seen:
                raise ValueError("A batch cannot write the same document twice")
            seen.add(document.id)
            prepared.append((write.operation, self._collection.document(document.id), document.to_firestore()))
        batch = self._client.batch()
        for operation, reference, data in prepared:
            if operation == "create":
                batch.create(reference, data)
            else:
                batch.set(reference, data)
        try:
            batch.commit(retry=None, timeout=REQUEST_TIMEOUT)
        except (AlreadyExists, Conflict):
            raise RepositoryConflictError("Batch create conflicts with an existing document") from None

    def create_if_absent(self, document: T) -> bool:
        """Atomically create the stable ID. False means it already exists, never overwritten."""
        if not isinstance(document, self._model):
            raise TypeError("Document does not match the repository model")
        document = self._model.model_validate(document.model_dump())
        reference = self._collection.document(document.id)

        def create(transaction):
            if reference.get(transaction=transaction, retry=None, timeout=REQUEST_TIMEOUT).exists:
                return False
            transaction.create(reference, document.to_firestore())
            return True

        try:
            return run_transaction(self._client, create)
        except (AlreadyExists, Conflict):
            return False
