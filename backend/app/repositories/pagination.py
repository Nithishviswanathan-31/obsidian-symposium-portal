"""Bounded document-ID pagination. Cursors are positions, never authorization tokens."""

import base64
import hashlib
import json
from dataclasses import dataclass
from typing import TypeVar

from app.db.errors import InvalidCursorError
from app.models.document import validate_document_id

DEFAULT_LIMIT = 25
MAX_LIMIT = 100
T = TypeVar("T")


def validate_limit(limit: int) -> int:
    if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
        raise ValueError("Limit must be an integer between 1 and 100")
    return limit


@dataclass(frozen=True)
class Page[T]:
    items: tuple[T, ...]
    next_cursor: str | None


def query_fingerprint(collection: str, field: str | None, value: object) -> str:
    payload = json.dumps([collection, field, value], separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def encode_cursor(document_id: str, fingerprint: str) -> str:
    raw = json.dumps({"v": 1, "id": document_id, "q": fingerprint}, separators=(",", ":"), ensure_ascii=False).encode()
    return base64.urlsafe_b64encode(raw).decode()


def decode_cursor(cursor: str, fingerprint: str) -> str:
    try:
        if not isinstance(cursor, str) or not 1 <= len(cursor) <= 4096:
            raise ValueError
        payload = json.loads(base64.b64decode(cursor, altchars=b"-_", validate=True))
        if (
            not isinstance(payload, dict) or set(payload) != {"v", "id", "q"}
            or type(payload["v"]) is not int or payload["v"] != 1
            or payload["q"] != fingerprint
        ):
            raise ValueError
        return validate_document_id(payload["id"])
    except (ValueError, TypeError, KeyError, UnicodeError):
        raise InvalidCursorError("Invalid cursor or cursor belongs to another query") from None
