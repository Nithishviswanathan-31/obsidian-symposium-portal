"""FastAPI dependency boundary; this is a shared client facade, not a unit of work."""

from collections.abc import Callable
from typing import TypeVar

from fastapi import Request
from google.cloud.firestore_v1 import Transaction

from app.core.config import Settings
from app.db.collections import Collection, SupportingCollection
from app.db.firestore import get_firestore_client
from app.models.document import MutableDocument
from app.repositories.firestore import FirestoreRepository
from app.repositories.transactions import run_transaction

T = TypeVar("T", bound=MutableDocument)
R = TypeVar("R")


class FirestoreDatabase:
    def __init__(self, settings: Settings):
        self._settings = settings

    @property
    def configured(self) -> bool:
        return self._settings.firestore_configured

    def repository(self, collection: Collection | SupportingCollection, model: type[T]) -> FirestoreRepository[T]:
        return FirestoreRepository(get_firestore_client(self._settings), collection, model)

    def transaction(self, operation: Callable[[Transaction], R], *, max_attempts: int = 5) -> R:
        return run_transaction(get_firestore_client(self._settings), operation, max_attempts=max_attempts)

    def reachable(self) -> bool:
        if not self.configured:
            return False
        try:
            client = get_firestore_client(self._settings)
            # One bounded read, no persisted health document. Existence is irrelevant.
            client.collection(Collection.EVENTS.value).document("foundation-readiness-probe").get(
                retry=None, timeout=2.0
            )
            return True
        except Exception:  # noqa: BLE001 - readiness must not expose SDK details
            # Never serialize an SDK exception, credential filename or provider response.
            return False


def get_database(request: Request) -> FirestoreDatabase:
    """Future service dependencies consume this facade; routes need no SDK objects."""
    return request.app.state.database
