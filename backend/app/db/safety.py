"""Fail-closed emulator guards. No collection wipe or production cleanup API."""

import re

from app.core.config import Settings
from app.db.errors import FirestoreConfigurationError


def require_emulator(settings: Settings) -> None:
    if (
        settings.app_env == "production"
        or not settings.firestore_emulator_host
        or not settings.firebase_project_id
        or not settings.firebase_project_id.startswith("demo-")
    ):
        raise FirestoreConfigurationError("This operation requires an explicit demo emulator project")


def require_test_cleanup(settings: Settings, *, confirmed_project_id: str) -> None:
    """Authorize only exact-project test cleanup; callers still supply exact document IDs."""
    require_emulator(settings)
    if (
        settings.app_env != "test"
        or not re.fullmatch(r"demo-obsidian-test-[a-f0-9]{8}", settings.firebase_project_id or "")
        or confirmed_project_id != settings.firebase_project_id
    ):
        raise FirestoreConfigurationError("Cleanup requires confirmation of the isolated test project")
