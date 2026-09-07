from concurrent.futures import ThreadPoolExecutor
from unittest.mock import MagicMock

import pytest
from google.auth.credentials import AnonymousCredentials

from app.core.config import Settings
from app.db import firestore as connection
from app.db.errors import FirestoreConfigurationError

pytestmark = pytest.mark.unit


@pytest.fixture
def sdk(monkeypatch):
    for name, value in (("_app", None), ("_client", None), ("_identity", None), ("_failed", False)):
        monkeypatch.setattr(connection, name, value)
    initialize = MagicMock()
    client = MagicMock()
    adc = MagicMock()
    monkeypatch.setattr(connection.firebase_admin, "initialize_app", initialize)
    monkeypatch.setattr(connection.firestore, "client", client)
    monkeypatch.setattr(connection.credentials, "ApplicationDefault", adc)
    return initialize, client, adc


def emulator_settings():
    return Settings(_env_file=None, app_env="test", firebase_project_id="demo-obsidian", firestore_emulator_host="127.0.0.1:8080")


def test_initialization_is_once_under_concurrency(sdk):
    initialize, client, adc = sdk
    settings = emulator_settings()
    with ThreadPoolExecutor(max_workers=8) as executor:
        clients = list(executor.map(lambda _: connection.get_firestore_client(settings), range(16)))
    assert all(item is client.return_value for item in clients)
    initialize.assert_called_once()
    client.assert_called_once_with(app=initialize.return_value)
    adc.assert_not_called()
    assert isinstance(initialize.call_args.args[0].get_credential(), AnonymousCredentials)
    assert initialize.call_args.args[1] == {"projectId": "demo-obsidian"}


def test_production_uses_adc(sdk):
    initialize, _, adc = sdk
    settings = Settings(_env_file=None, app_env="production", firebase_project_id="obsidian-production", jwt_signing_key="production-test-key-" + "x" * 32)
    connection.get_firestore_client(settings)
    adc.assert_called_once_with()
    adc.return_value.get_credential.assert_called_once_with()
    assert initialize.call_args.args[0] is adc.return_value


def test_invalid_credentials_are_sanitized_and_fail_closed(sdk):
    initialize, _, adc = sdk
    adc.return_value.get_credential.side_effect = RuntimeError("PRIVATE_KEY_SENTINEL")
    settings = Settings(_env_file=None, app_env="production", firebase_project_id="obsidian-production", jwt_signing_key="production-test-key-" + "x" * 32)
    with pytest.raises(FirestoreConfigurationError) as error:
        connection.get_firestore_client(settings)
    assert "PRIVATE_KEY_SENTINEL" not in str(error.value)
    with pytest.raises(FirestoreConfigurationError):
        connection.get_firestore_client(settings)
    initialize.assert_not_called()


def test_client_failure_does_not_initialize_admin_twice(sdk):
    initialize, client, _ = sdk
    client.side_effect = RuntimeError("invalid client")
    for _ in range(2):
        with pytest.raises(FirestoreConfigurationError):
            connection.get_firestore_client(emulator_settings())
    initialize.assert_called_once()


def test_switching_project_or_ambient_host_is_rejected(sdk, monkeypatch):
    connection.get_firestore_client(emulator_settings())
    other = Settings(_env_file=None, app_env="test", firebase_project_id="demo-another", firestore_emulator_host="127.0.0.1:8080")
    with pytest.raises(FirestoreConfigurationError):
        connection.get_firestore_client(other)
    monkeypatch.setenv("FIRESTORE_EMULATOR_HOST", "remote.invalid:8080")
    with pytest.raises(FirestoreConfigurationError):
        connection.get_firestore_client(emulator_settings())


def test_production_rechecks_ambient_emulator_and_missing_config(sdk, monkeypatch):
    settings = Settings(_env_file=None, app_env="production", firebase_project_id="obsidian-production", jwt_signing_key="production-test-key-" + "x" * 32)
    monkeypatch.setenv("FIRESTORE_EMULATOR_HOST", "127.0.0.1:8080")
    with pytest.raises(FirestoreConfigurationError):
        connection.get_firestore_client(settings)
    with pytest.raises(FirestoreConfigurationError):
        connection.get_firestore_client(Settings(_env_file=None, app_env="test", firestore_emulator_host=None))
