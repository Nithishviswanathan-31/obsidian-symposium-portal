"""One named Firebase Admin app/client per process, with explicit environment binding."""

import os
from threading import Lock

import firebase_admin
from firebase_admin import credentials, firestore
from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore_v1 import Client

from app.core.config import Settings
from app.db.errors import FirestoreConfigurationError
from app.db.safety import require_emulator

_lock = Lock()
_app: firebase_admin.App | None = None
_client: Client | None = None
_identity: tuple[str, str | None, str | None] | None = None
_failed = False
_APP_NAME = "obsidian"


class _EmulatorCredential(credentials.Base):
    """Anonymous transport credential used only after strict emulator validation."""

    def get_credential(self) -> AnonymousCredentials:
        return AnonymousCredentials()


def get_firestore_client(settings: Settings) -> Client:
    global _app, _client, _identity, _failed
    if not settings.firestore_configured:
        raise FirestoreConfigurationError("Firestore is not configured")
    identity = (settings.app_env, settings.firebase_project_id, settings.firestore_emulator_host)
    with _lock:
        ambient = os.environ.get("FIRESTORE_EMULATOR_HOST")
        if ambient is not None and ambient != settings.firestore_emulator_host:
            raise FirestoreConfigurationError("Conflicting process emulator configuration")
        if _identity is not None and identity != _identity:
            raise FirestoreConfigurationError("Firestore configuration cannot change within a process")
        if _failed:
            raise FirestoreConfigurationError("Firestore initialization failed; correct configuration and restart")
        if _client is not None:
            return _client
        if settings.app_env != "production":
            require_emulator(settings)
            # The official Firestore transport reads this variable, including when
            # configuration was loaded from backend/.env rather than the OS.
            os.environ["FIRESTORE_EMULATOR_HOST"] = settings.firestore_emulator_host
            credential = _EmulatorCredential()
        else:
            credential = credentials.ApplicationDefault()
        _identity = identity
        try:
            # Resolve ADC before constructing the Admin app. Invalid/missing identity
            # fails closed. Reachability and IAM are tested separately by readiness.
            credential.get_credential()
            _app = firebase_admin.initialize_app(
                credential, {"projectId": settings.firebase_project_id}, name=_APP_NAME
            )
            _client = firestore.client(app=_app)
        except Exception:  # noqa: BLE001 - normalize provider/credential failures
            _failed = True
            raise FirestoreConfigurationError("Firestore identity or client initialization is invalid") from None
        return _client
