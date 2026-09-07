import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    # Tests never consume workstation Firebase/JWT settings or local .env files.
    for key in ("FIREBASE_PROJECT_ID", "FIRESTORE_EMULATOR_HOST", "APP_ENV", "CORS_ORIGINS"):
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def client():
    settings = Settings(_env_file=None, app_env="test", cors_origins=[])
    with TestClient(create_app(settings)) as test_client:
        yield test_client
