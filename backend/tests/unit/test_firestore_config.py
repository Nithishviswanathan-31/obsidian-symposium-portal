import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.db.errors import FirestoreConfigurationError
from app.db.safety import require_emulator, require_test_cleanup

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("options", [
    {"app_env": "invalid"},
    {"app_env": "production"},
    {"app_env": "production", "firebase_project_id": "demo-obsidian"},
    {"app_env": "production", "firebase_project_id": "obsidian-production", "firestore_emulator_host": "127.0.0.1:8080"},
    {"app_env": "development", "firebase_project_id": "obsidian-production", "firestore_emulator_host": "127.0.0.1:8080"},
    {"app_env": "test", "firestore_emulator_host": "127.0.0.1:8080"},
    {"app_env": "test", "firebase_project_id": "demo-obsidian"},
    {"app_env": "test", "firebase_project_id": "test-obsidian", "firestore_emulator_host": "127.0.0.1:8080"},
])
def test_invalid_configuration_is_rejected(options):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **options)


@pytest.mark.parametrize("host", ["", "https://localhost:8080", "8.8.8.8:8080", "localhost", "localhost:0", "localhost:65536", "localhost:8080/path", "user@localhost:8080", "localhost:8080?x=1"])
def test_unsafe_emulator_hosts_are_rejected(host):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="test", firebase_project_id="demo-obsidian", firestore_emulator_host=host)


@pytest.mark.parametrize("host", ["127.0.0.1:8080", "localhost:8080", "[::1]:8080"])
def test_loopback_demo_configuration(host):
    settings = Settings(_env_file=None, app_env="test", firebase_project_id="demo-obsidian", firestore_emulator_host=host)
    assert settings.firestore_configured
    require_emulator(settings)


def test_production_project_without_emulator_is_valid():
    settings = Settings(_env_file=None, app_env="production", firebase_project_id="obsidian-production", jwt_signing_key="production-test-key-" + "x" * 32)
    assert settings.firestore_configured
    with pytest.raises(FirestoreConfigurationError):
        require_emulator(settings)
    with pytest.raises(FirestoreConfigurationError):
        require_test_cleanup(settings, confirmed_project_id="obsidian-production")


def test_unconfigured_emulator_operation_fails_closed():
    with pytest.raises(FirestoreConfigurationError):
        require_emulator(Settings(_env_file=None, app_env="test"))


def test_cleanup_requires_isolated_test_project_and_confirmation():
    settings = Settings(_env_file=None, app_env="test", firebase_project_id="demo-obsidian-test-1234abcd", firestore_emulator_host="127.0.0.1:8080")
    require_test_cleanup(settings, confirmed_project_id=settings.firebase_project_id)
    with pytest.raises(FirestoreConfigurationError):
        require_test_cleanup(settings, confirmed_project_id="demo-obsidian")
    shared = Settings(_env_file=None, app_env="test", firebase_project_id="demo-obsidian", firestore_emulator_host="127.0.0.1:8080")
    with pytest.raises(FirestoreConfigurationError):
        require_test_cleanup(shared, confirmed_project_id="demo-obsidian")
