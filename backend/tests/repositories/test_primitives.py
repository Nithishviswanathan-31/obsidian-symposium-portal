"""SDK interaction contracts using explicit unit doubles; not emulator verification."""

from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest

from app.db.collections import Collection
from app.db.errors import InvalidCursorError, RepositoryConflictError
from app.models.document import MutableDocument
from app.repositories import transactions
from app.repositories.firestore import BatchWrite, FirestoreRepository
from app.repositories.pagination import decode_cursor, encode_cursor, query_fingerprint

pytestmark = pytest.mark.repository


def document(document_id="a"):
    now = datetime.now(UTC)
    return MutableDocument(id=document_id, created_at=now, updated_at=now)


def snapshot(document_id):
    item = MagicMock()
    item.id = document_id
    item.exists = True
    item.to_dict.return_value = document(document_id).to_firestore()
    return item


@pytest.fixture
def setup_repo():
    client = MagicMock()
    collection = client.collection.return_value
    query = MagicMock()
    collection.order_by.return_value = query
    query.where.return_value = query
    query.start_after.return_value = query
    query.limit.return_value = query
    query.get.return_value = []
    return FirestoreRepository(client, Collection.EVENTS, MutableDocument), client, query


@pytest.mark.parametrize("limit", [0, -1, 101, True, 1.5, "25"])
def test_invalid_limits_never_query(setup_repo, limit):
    repo, client, _ = setup_repo
    with pytest.raises(ValueError):
        repo.bounded_list(limit=limit)
    client.collection.return_value.order_by.assert_not_called()


@pytest.mark.parametrize("limit", [25, 100])
def test_bounded_query_limit_and_no_offsets(setup_repo, limit):
    repo, _, query = setup_repo
    result = repo.bounded_list() if limit == 25 else repo.bounded_list(limit=limit)
    assert result.items == ()
    query.limit.assert_called_once_with(limit)
    query.get.assert_called_once_with(retry=None, timeout=5.0)
    query.offset.assert_not_called()


def test_cursor_continuation_uses_document_position_and_query_scope(setup_repo):
    repo, _, query = setup_repo
    query.get.return_value = [snapshot("a"), snapshot("b")]
    page = repo.bounded_list(limit=2, field="version", value=1)
    assert [item.id for item in page.items] == ["a", "b"]
    repo.bounded_list(limit=2, cursor=page.next_cursor, field="version", value=1)
    query.start_after.assert_called_once()
    with pytest.raises(InvalidCursorError):
        repo.bounded_list(cursor=page.next_cursor, field="version", value=2)
    other = FirestoreRepository(MagicMock(), Collection.USERS, MutableDocument)
    with pytest.raises(InvalidCursorError):
        other.bounded_list(cursor=page.next_cursor, field="version", value=1)


@pytest.mark.parametrize("cursor", ["not-base64", "e30=", "x" * 4097, "bnVsbA=="])
def test_malformed_cursor_is_rejected(setup_repo, cursor):
    with pytest.raises(InvalidCursorError):
        setup_repo[0].bounded_list(cursor=cursor)


def test_maximum_unicode_id_cursor_roundtrip():
    fingerprint = query_fingerprint("events", None, None)
    document_id = "é" * 750
    assert decode_cursor(encode_cursor(document_id, fingerprint), fingerprint) == document_id


def test_batch_get_one_rpc_restores_order_and_missing(setup_repo):
    repo, client, _ = setup_repo
    client.get_all.return_value = [snapshot("b"), snapshot("a")]
    results = repo.batch_get(["a", "missing", "b"])
    assert [item.id if item else None for item in results] == ["a", None, "b"]
    client.get_all.assert_called_once()
    client.collection.return_value.document.return_value.get.assert_not_called()


@pytest.mark.parametrize("ids", [[], ["a", "a"], [str(i) for i in range(101)], "a"])
def test_invalid_batch_get_rejected_before_rpc(setup_repo, ids):
    repo, client, _ = setup_repo
    with pytest.raises(ValueError):
        repo.batch_get(ids)
    client.get_all.assert_not_called()


def test_get_one_does_not_hide_ambiguous_matches(setup_repo):
    repo, client, _ = setup_repo
    query = client.collection.return_value.where.return_value
    query.limit.return_value.get.return_value = [snapshot("a"), snapshot("b")]
    with pytest.raises(RepositoryConflictError):
        repo.get_one_by_field("version", 1)
    query.limit.assert_called_once_with(2)


def test_batch_write_validates_every_item_before_committing(setup_repo):
    repo, client, _ = setup_repo
    with pytest.raises(ValueError):
        repo.batch_write([BatchWrite("create", document()), BatchWrite("replace", document())])
    client.batch.assert_not_called()
    repo.batch_write([BatchWrite("create", document("a")), BatchWrite("replace", document("b"))])
    client.batch.return_value.create.assert_called_once()
    client.batch.return_value.set.assert_called_once()
    client.batch.return_value.commit.assert_called_once_with(retry=None, timeout=5.0)


@pytest.mark.parametrize("size", [0, 101])
def test_batch_write_size_bound(setup_repo, size):
    repo, client, _ = setup_repo
    with pytest.raises(ValueError):
        repo.batch_write([BatchWrite("create", document(str(i))) for i in range(size)])
    client.batch.assert_not_called()


def test_transaction_wrapper_uses_official_retry_wrapper(monkeypatch):
    client = MagicMock()
    operation = MagicMock()
    decorator = MagicMock()
    monkeypatch.setattr(transactions, "transactional", decorator)
    result = transactions.run_transaction(client, operation, max_attempts=3)
    client.transaction.assert_called_once_with(max_attempts=3)
    decorator.assert_called_once_with(operation)
    decorator.return_value.assert_called_once_with(client.transaction.return_value)
    assert result is decorator.return_value.return_value
    with pytest.raises(ValueError):
        transactions.run_transaction(client, operation, max_attempts=11)


@pytest.mark.parametrize("exists", [True, False])
def test_create_if_absent_reads_before_create(setup_repo, monkeypatch, exists):
    from app.repositories import firestore
    repo, client, _ = setup_repo
    transaction = MagicMock()
    reference = client.collection.return_value.document.return_value
    reference.get.return_value.exists = exists
    monkeypatch.setattr(firestore, "run_transaction", lambda actual_client, callback: callback(transaction))
    assert repo.create_if_absent(document()) is not exists
    reference.get.assert_called_once_with(transaction=transaction, retry=None, timeout=5.0)
    assert transaction.create.call_count == (0 if exists else 1)
