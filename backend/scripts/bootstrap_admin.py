"""One-time, interactive production Admin bootstrap.

This command is intentionally separate from the HTTP API. It can create only
the first ADMIN account by default. --additional requires an existing ADMIN
login. Both modes use the existing AuthService password hasher and email claims.
"""

import argparse
import warnings
from datetime import UTC, datetime
from getpass import GetPassWarning, getpass
from uuid import uuid4

from app.core.config import Settings
from app.db.collections import Collection, SupportingCollection
from app.db.firestore import get_firestore_client
from app.models.auth import UserDocument, UserRole
from app.repositories.transactions import run_transaction
from app.services.auth import AuthService, claim_id, normalize_email

REFERENCE_PROJECT = "obsidian-b25e6"


def _validate_runtime(settings: Settings) -> None:
    if settings.app_env != "production":
        raise SystemExit("Admin bootstrap requires APP_ENV=production")
    if settings.firebase_project_id != REFERENCE_PROJECT:
        raise SystemExit(f"Admin bootstrap requires Firebase project {REFERENCE_PROJECT}")
    if settings.firestore_emulator_host is not None:
        raise SystemExit("Admin bootstrap refuses Firestore Emulator configuration")
    if not settings.jwt_signing_key:
        raise SystemExit("Admin bootstrap requires JWT_SIGNING_KEY")


def _prompt_credentials() -> tuple[str, str, str]:
    email = input("Admin email: ").strip()
    full_name = input("Admin full name: ").strip()
    password = getpass("Admin password: ")
    confirmation = getpass("Confirm admin password: ")
    if password != confirmation:
        raise SystemExit("Passwords did not match")
    return email, full_name, password


def create_admin(settings: Settings, email: str, full_name: str, password: str, *, actor_id: str | None = None) -> str:
    normalized_email = normalize_email(email)
    if not full_name:
        raise SystemExit("Admin full name is required")

    client = get_firestore_client(settings)
    auth = AuthService(client, settings)
    password_hash = auth.hash_password(password)
    user_id = uuid4().hex
    now = datetime.now(UTC)
    user = UserDocument(
        id=user_id,
        email=email,
        normalized_email=normalized_email,
        full_name=" ".join(full_name.split()),
        role=UserRole.ADMIN,
        is_active=True,
        password_hash=password_hash,
        created_at=now,
        updated_at=now,
    )
    claim_ref = client.collection(SupportingCollection.UNIQUE_CLAIMS.value).document(
        claim_id("user-email", normalized_email)
    )
    user_ref = client.collection(Collection.USERS.value).document(user_id)
    audit_ref = client.collection(Collection.AUDIT_LOGS.value).document(uuid4().hex)

    def create_first_admin(transaction) -> None:
        existing_admin = next(
            transaction.get(client.collection(Collection.USERS.value).where("role", "==", UserRole.ADMIN.value).limit(1)),
            None,
        )
        if actor_id is None:
            if existing_admin is not None and existing_admin.exists:
                raise SystemExit("An ADMIN account already exists; bootstrap refused")
        else:
            actor = next(transaction.get(client.collection(Collection.USERS.value).document(actor_id)), None)
            if actor is None or not actor.exists or (actor.to_dict() or {}).get("role") != UserRole.ADMIN.value or not (actor.to_dict() or {}).get("is_active", False):
                raise SystemExit("An active existing ADMIN is required")
        existing_claim = next(transaction.get(claim_ref), None)
        if existing_claim is not None and existing_claim.exists:
            raise SystemExit("An account with that email already exists; bootstrap refused")
        transaction.create(claim_ref, {
            "namespace": "user-email",
            "normalized_value": normalized_email,
            "target_id": user_id,
            "created_at": now,
        })
        transaction.create(user_ref, user.to_firestore())
        transaction.create(audit_ref, {
            "actor_user_id": actor_id or user_id,
            "action": "ADMIN_CREATE" if actor_id else "ADMIN_BOOTSTRAP",
            "entity_type": "user",
            "entity_id": user_id,
            "metadata": {"role": UserRole.ADMIN.value},
            "created_at": now,
        })

    run_transaction(client, create_first_admin)
    return user_id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--additional", action="store_true", help="Authenticate an existing Admin before creating another")
    args = parser.parse_args()
    warnings.simplefilter("error", GetPassWarning)
    settings = Settings()
    _validate_runtime(settings)
    actor_id = None
    if args.additional:
        auth = AuthService(get_firestore_client(settings), settings)
        existing_email = input("Existing Admin email: ").strip()
        _, token = auth.login(email=existing_email, password=getpass("Existing Admin password: "))
        actor = auth.authenticate(token)
        auth.logout(actor)
        if actor.user.role != UserRole.ADMIN:
            raise SystemExit("An active existing ADMIN is required")
        actor_id = actor.user.id
    email, full_name, password = _prompt_credentials()
    create_admin(settings, email, full_name, password, actor_id=actor_id)
    print("ADMIN_ACCOUNT=CREATED")


if __name__ == "__main__":
    main()
