"""Real emulator tests. Opt in with OBSIDIAN_TEST_EMULATOR_HOST; no fake fallback."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from pydantic import StrictInt

from app.core.config import Settings
from app.db.collections import Collection
from app.db.errors import RepositoryConflictError
from app.db.firestore import get_firestore_client
from app.db.safety import require_test_cleanup
from app.db.session import FirestoreDatabase
from app.models.document import MutableDocument
from app.repositories.firestore import BatchWrite, FirestoreRepository
from app.repositories.transactions import run_transaction

pytestmark = pytest.mark.emulator


class SampleDocument(MutableDocument):
    count: StrictInt = 0


@pytest.fixture(scope="module")
def emulator():
    host = os.environ.get("OBSIDIAN_TEST_EMULATOR_HOST")
    project = os.environ.get("OBSIDIAN_TEST_PROJECT_ID")
    if not host or not project:
        pytest.skip("BLOCKED: explicit emulator host/test project absent; run scripts/test_emulator.ps1")
    settings = Settings(
        _env_file=None, app_env="test", cors_origins=[],
        firebase_project_id=project,
        firestore_emulator_host=host,
    )
    require_test_cleanup(settings, confirmed_project_id=project)
    client = get_firestore_client(settings)
    # Allow the newly started Java emulator to warm up once. Actual readiness
    # still uses its independent two-second/no-retry production contract.
    client.collection(Collection.EVENTS.value).document("foundation-readiness-probe").get(
        retry=None, timeout=10.0
    )
    if not FirestoreDatabase(settings).reachable():
        pytest.fail("Explicitly configured Firestore Emulator is unreachable; no fallback is permitted")
    yield settings, client


@pytest.fixture
def records(emulator):
    settings, client = emulator
    ids = []
    prefix = uuid4().hex

    def make(suffix="a", **values):
        document_id = prefix + "-" + suffix
        if document_id not in ids:
            ids.append(document_id)
        now = datetime.now(UTC)
        return SampleDocument(id=document_id, created_at=now, updated_at=now, **values)

    yield FirestoreRepository(client, Collection.EVENTS, SampleDocument), make
    # Delete only exact test-created IDs, after rechecking project AND emulator binding.
    require_test_cleanup(settings, confirmed_project_id=settings.firebase_project_id)
    assert get_firestore_client(settings) is client
    assert client.project == settings.firebase_project_id
    batch = client.batch()
    for document_id in ids:
        batch.delete(client.collection(Collection.EVENTS.value).document(document_id))
    if ids:
        batch.commit(retry=None, timeout=5.0)


def test_real_admin_client_and_readiness(emulator):
    settings, client = emulator
    assert get_firestore_client(settings) is client
    assert FirestoreDatabase(settings).reachable()


def test_roundtrip_batch_and_cursor(records):
    repo, make = records
    documents = [make(letter, count=7) for letter in ("a", "b", "c")]
    repo.batch_write([BatchWrite("create", item) for item in documents])
    assert repo.get_by_id(documents[0].id) == documents[0]
    assert repo.get_one_by_field("count", 900) is None
    with pytest.raises(RepositoryConflictError):
        repo.get_one_by_field("count", 7)
    page = repo.bounded_list(limit=2, field="count", value=7)
    assert [item.id for item in page.items] == [item.id for item in documents[:2]]
    next_page = repo.bounded_list(limit=2, cursor=page.next_cursor, field="count", value=7)
    assert [item.id for item in next_page.items] == [documents[2].id]
    assert next_page.next_cursor is None
    assert repo.batch_get([documents[2].id, "missing", documents[0].id]) == (documents[2], None, documents[0])


def test_create_if_absent_race_never_overwrites(records):
    repo, make = records
    item = make(count=11)
    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(lambda _: repo.create_if_absent(item), range(4)))
    assert outcomes.count(True) == 1
    assert outcomes.count(False) == 3
    assert repo.get_by_id(item.id).count == 11


def test_transaction_commit_and_rollback(emulator, records):
    _, client = emulator
    repo, make = records
    item = make()
    repo.create_if_absent(item)
    reference = client.collection(Collection.EVENTS.value).document(item.id)

    def increment(transaction):
        existing = reference.get(transaction=transaction, retry=None, timeout=5.0)
        next_count = existing.to_dict()["count"] + 1
        transaction.update(reference, {"count": next_count})
        return next_count

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda _: run_transaction(client, increment), range(3)))
    assert sorted(results) == [1, 2, 3]
    assert repo.get_by_id(item.id).count == 3

    def abort(transaction):
        transaction.update(reference, {"count": 99})
        raise ValueError("abort this transaction")

    with pytest.raises(ValueError):
        run_transaction(client, abort)
    assert repo.get_by_id(item.id).count == 3


def test_batch_is_atomic_when_create_conflicts(records):
    repo, make = records
    existing, other = make("existing"), make("other")
    repo.create_if_absent(existing)
    with pytest.raises(RepositoryConflictError):
        repo.batch_write([BatchWrite("create", other), BatchWrite("create", existing)])
    assert repo.get_by_id(other.id) is None


def test_browser_firestore_access_is_denied(emulator):
    settings, _ = emulator
    base = f"http://{settings.firestore_emulator_host}/v1/projects/{settings.firebase_project_id}/databases/(default)/documents/events"
    # No Admin authorization header. The same deny-all rule applies even with a user identity.
    with httpx.Client(trust_env=False, timeout=5.0) as client:
        assert client.get(base + "/browser-probe").status_code == 403
        assert client.patch(base + "/browser-probe", json={"fields": {}}).status_code == 403
