"""Native Firestore transactions with bounded retries, not SQL-style sessions."""

from collections.abc import Callable
from typing import TypeVar

from google.cloud.firestore_v1 import Client, Transaction, transactional

T = TypeVar("T")


def run_transaction[T](client: Client, operation: Callable[[Transaction], T], *, max_attempts: int = 10) -> T:
    """The SDK retries conflicts; callbacks must read before writes and have no external I/O."""
    if type(max_attempts) is not int or not 1 <= max_attempts <= 10:
        raise ValueError("Transaction max_attempts must be between 1 and 10")
    return transactional(operation)(client.transaction(max_attempts=max_attempts))
