from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from app.core.access import AccessContext, Role
from app.db.collections import Collection, SupportingCollection
from app.models.document import MutableDocument, Paise, ScoreUnits, validate_document_id

pytestmark = pytest.mark.unit


def test_collection_integrity_and_schema_coverage():
    names = [item.value for item in Collection] + [item.value for item in SupportingCollection]
    assert len(Collection) == 25
    assert len(names) == len(set(names))
    schema = (Path(__file__).resolve().parents[3] / "docs/firestore-schema.md").read_text(encoding="utf-8")
    assert all(f"| `{name}` |" in schema for name in names)


def test_utc_document_round_trip_and_path_id():
    local = datetime(2026, 9, 6, 12, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    document = MutableDocument(id="stable-id", created_at=local, updated_at=local)
    assert document.created_at.tzinfo == UTC
    assert "id" not in document.to_firestore()
    assert MutableDocument.from_firestore(document.id, document.to_firestore()) == document
    with pytest.raises(ValueError):
        MutableDocument.from_firestore("other", {**document.to_firestore(), "id": "spoofed"})


@pytest.mark.parametrize("value", ["", "a/b", ".", "..", "__reserved__", "x" * 1501, 123])
def test_invalid_document_ids(value):
    with pytest.raises(ValueError):
        validate_document_id(value)


def test_naive_or_reversed_timestamps_are_rejected():
    now = datetime.now(UTC)
    with pytest.raises(ValidationError):
        MutableDocument(id="a", created_at=datetime.now(), updated_at=now)
    with pytest.raises(ValidationError):
        MutableDocument(id="a", created_at=now, updated_at=now - timedelta(seconds=1))


@pytest.mark.parametrize("value", [True, 1.2, "20000"])
def test_money_and_score_are_strict_integers(value):
    for kind in (Paise, ScoreUnits):
        with pytest.raises(ValidationError):
            TypeAdapter(kind).validate_python(value)
    assert TypeAdapter(Paise).validate_python(20000) == 20000


def test_access_context_does_not_invent_an_authenticated_public_user():
    with pytest.raises(ValueError):
        AccessContext("", Role.PUBLIC, frozenset(), frozenset(), frozenset(), frozenset())
