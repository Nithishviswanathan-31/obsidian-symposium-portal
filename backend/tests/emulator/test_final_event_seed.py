import os

import pytest
from scripts.seed_final_events import TARGET_CODES, seed_final_events

from app.core.config import Settings
from app.db.firestore import get_firestore_client
from app.models.events import EventCapability
from app.services.events import EventService

pytestmark = pytest.mark.emulator


def test_final_event_seed_is_idempotent_and_scoped():
    host = os.environ.get("OBSIDIAN_TEST_EMULATOR_HOST")
    project = os.environ.get("OBSIDIAN_TEST_PROJECT_ID")
    if not host or not project:
        pytest.skip("BLOCKED: explicit emulator host/test project absent; run scripts/test_emulator.ps1")
    settings = Settings(_env_file=None, app_env="test", firebase_project_id=project, firestore_emulator_host=host, jwt_signing_key="seed-test-" + "x" * 32)
    service = EventService(get_firestore_client(settings))
    first = seed_final_events(service)
    second = seed_final_events(service)
    assert set(first) == set(TARGET_CODES) and set(second) == set(TARGET_CODES)
    assert set(first.values()) <= {"CREATED", "UPDATED"}
    assert set(second.values()) == {"UPDATED"}, (first, second)
    events = [service.events.get_one_by_field("code", code) for code in TARGET_CODES]
    assert all(event is not None and event.fee_paise == 20000 for event in events)
    byte_knight = service.events.get_one_by_field("code", "BYTE-KNIGHT")
    eagle_eye = service.events.get_one_by_field("code", "EAGLE-EYE")
    assert byte_knight and byte_knight.capability == EventCapability.INDIVIDUAL and byte_knight.min_team_size == 1 and byte_knight.max_team_size == 1
    assert eagle_eye and eagle_eye.duration is None
    cipher_talk = service.events.get_one_by_field("code", "CIPHERTALK")
    assert cipher_talk and cipher_talk.submission_deadline == "On or before 15th September 2026"
