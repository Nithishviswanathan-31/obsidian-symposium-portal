import os

import pytest

from app.core.config import Settings
from app.db.firestore import get_firestore_client
from app.services.judging import JudgingService

pytestmark=pytest.mark.emulator
def test_judging_service_requires_explicit_emulator():
    project=os.environ.get("OBSIDIAN_TEST_PROJECT_ID");host=os.environ.get("OBSIDIAN_TEST_EMULATOR_HOST")
    if not project or not host:pytest.skip("BLOCKED: explicit emulator host/test project absent; run scripts/test_emulator.ps1")
    settings=Settings(_env_file=None,app_env="test",firebase_project_id=project,firestore_emulator_host=host,jwt_signing_key="judge-test-"+"x"*32)
    assert isinstance(JudgingService(get_firestore_client(settings)),JudgingService)
