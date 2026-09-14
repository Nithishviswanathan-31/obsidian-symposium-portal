"""Authentication use cases. This module owns secrets and Firestore transaction boundaries."""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import Any
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from google.cloud.firestore_v1 import Client

from app.core.config import Settings
from app.db.collections import Collection, SupportingCollection
from app.models.auth import (
    ParticipantDocument,
    PasswordResetTokenDocument,
    SessionDocument,
    UserDocument,
    UserRole,
)
from app.models.judging import JudgeProfileDocument
from app.repositories.transactions import run_transaction


class AuthError(RuntimeError):
    """Safe error code for API mapping; never contains provider or credential details."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class DuplicateEmailError(AuthError):
    def __init__(self): super().__init__("email_already_registered")


class InvalidCredentialsError(AuthError):
    def __init__(self): super().__init__("invalid_credentials")


class InactiveUserError(AuthError):
    def __init__(self): super().__init__("account_inactive")


class InvalidSessionError(AuthError):
    def __init__(self): super().__init__("invalid_session")


class InvalidResetTokenError(AuthError):
    def __init__(self): super().__init__("invalid_reset_token")


class RateLimitError(AuthError):
    def __init__(self): super().__init__("rate_limited")


def normalize_email(email: str) -> str:
    normalized = " ".join(email.strip().split()).casefold()
    if len(normalized) > 320 or normalized.count("@") != 1:
        raise ValueError("Invalid email")
    local, domain = normalized.rsplit("@", 1)
    if not local or not domain or "." not in domain or any(ch.isspace() for ch in normalized):
        raise ValueError("Invalid email")
    return f"{local}@{domain}"


def claim_id(namespace: str, value: str) -> str:
    return hashlib.sha256(f"{namespace}\0{value}".encode()).hexdigest()


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(UTC)


def _transaction_snapshot(transaction, reference):
    """Firestore's transaction get returns a generator even for one document."""
    return next(transaction.get(reference), None)


@dataclass(frozen=True)
class AuthenticatedUser:
    user: UserDocument
    session: SessionDocument


class AuthService:
    def __init__(self, client: Client, settings: Settings):
        if not settings.jwt_signing_key:
            raise AuthError("authentication_not_configured")
        self.client = client
        self.settings = settings
        self.passwords = PasswordHasher(
            time_cost=3, memory_cost=65536, parallelism=2, hash_len=32, salt_len=16
        )
        self._rate_lock = Lock()
        self._rate: dict[str, list[float]] = {}
        self._test_reset_tokens: dict[str, str] = {}

    def _check_rate(self, key: str) -> None:
        now = _now().timestamp()
        with self._rate_lock:
            values = [stamp for stamp in self._rate.get(key, []) if stamp > now - 60]
            if len(values) >= self.settings.auth_rate_limit_per_minute:
                self._rate[key] = values
                raise RateLimitError()
            values.append(now)
            self._rate[key] = values

    def hash_password(self, password: str) -> str:
        if not isinstance(password, str) or len(password) < self.settings.password_min_length or len(password) > 128:
            raise ValueError("Password does not meet the configured length policy")
        return self.passwords.hash(password)

    def verify_password(self, password: str, password_hash: str) -> bool:
        try:
            return self.passwords.verify(password_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False

    def _user_ref(self, user_id: str):
        return self.client.collection(Collection.USERS.value).document(user_id)

    def _participant_ref(self, user_id: str):
        return self.client.collection(Collection.PARTICIPANTS.value).document(user_id)

    def _session_ref(self, session_id: str):
        return self.client.collection(SupportingCollection.AUTH_SESSIONS.value).document(session_id)

    def _public_user(self, user: UserDocument) -> dict[str, Any]:
        return {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role.value,
            "is_active": user.is_active,
            "created_at": user.created_at,
            "updated_at": user.updated_at,
        }

    def get_participant(self, user_id: str) -> ParticipantDocument | None:
        snapshot = self._participant_ref(user_id).get()
        if not snapshot.exists:
            return None
        return ParticipantDocument.from_firestore(snapshot.id, snapshot.to_dict())

    def get_user(self, user_id: str) -> UserDocument | None:
        snapshot = self._user_ref(user_id).get()
        if not snapshot.exists:
            return None
        return UserDocument.from_firestore(snapshot.id, snapshot.to_dict())

    def prepare_participant(self, *, email, full_name, password, **profile):
        """Prepare credentials once outside retry callbacks; no account/session writes."""
        timestamp = _now()
        user_id = uuid4().hex
        user = UserDocument(
            id=user_id, email=email.strip(), normalized_email=normalize_email(email),
            full_name=full_name.strip(), password_hash=self.hash_password(password),
            created_at=timestamp, updated_at=timestamp,
        )
        participant = ParticipantDocument(
            id=user_id, user_id=user_id, created_at=timestamp, updated_at=timestamp, **profile,
        )
        return user, participant

    def participant_claim(self, user):
        return self.client.collection(SupportingCollection.UNIQUE_CLAIMS.value).document(
            claim_id("user-email", user.normalized_email)
        )

    def validate_prepared_participant(self, tx, user):
        snapshot = _transaction_snapshot(tx, self.participant_claim(user))
        if snapshot is not None and snapshot.exists:
            raise DuplicateEmailError()

    def write_prepared_participant(self, tx, user, participant):
        tx.create(self.participant_claim(user), {
            "namespace": "user-email", "normalized_value": user.normalized_email,
            "target_id": user.id, "created_at": user.created_at,
        })
        tx.create(self._user_ref(user.id), user.to_firestore())
        tx.create(self._participant_ref(user.id), participant.to_firestore())

    def register(
        self, *, email: str, full_name: str, password: str,
        contact_phone: str | None = None, whatsapp_number: str | None = None,
        college: str | None = None, department: str | None = None,
        course: str | None = None, student_id: str | None = None,
        year_of_study: int | None = None, semester: int | None = None,
    ) -> tuple[dict[str, Any], str]:
        user, participant = self.prepare_participant(
            email=email, full_name=full_name, password=password,
            contact_phone=contact_phone, whatsapp_number=whatsapp_number, college=college,
            department=department, course=course, student_id=student_id,
            year_of_study=year_of_study, semester=semester,
        )

        def create(txn):
            self.validate_prepared_participant(txn, user)
            self.write_prepared_participant(txn, user, participant)

        try:
            run_transaction(self.client, create)
        except DuplicateEmailError:
            raise
        except Exception as error:
            # Under concurrent emulator/Firestore contention the SDK can exhaust
            # its bounded transaction retries instead of returning the claim
            # conflict directly.  Treat that race as the same controlled
            # duplicate response; the transaction is atomic and no partial user
            # documents are committed.
            message = str(error).lower()
            if "already exists" in message or (
                "transaction" in message
                and any(marker in message for marker in ("attempt", "contention", "aborted", "deadline"))
            ):
                raise DuplicateEmailError() from None
            raise
        _, token = self._create_session(user)
        return self._public_user(user), token

    def update_participant(self, user_id: str, data: dict[str, Any]) -> ParticipantDocument | None:
        participant = self.get_participant(user_id)
        if participant is None:
            return None
        merged = participant.model_dump()
        full_name = data.pop("full_name", None)
        merged.update(data)
        merged["updated_at"] = _now()
        updated = ParticipantDocument.model_validate(merged)
        self._participant_ref(user_id).set(updated.to_firestore())
        if full_name is not None:
            user = self.get_user(user_id)
            if user is not None:
                self._user_ref(user_id).set(user.model_copy(update={"full_name": full_name, "updated_at": _now()}).to_firestore())
        return updated

    def create_judge(self, *, email: str, full_name: str, password: str) -> dict[str, Any]:
        """Provision a judge account and profile without creating a participant record."""
        normalized = normalize_email(email)
        password_hash = self.hash_password(password)
        user_id = uuid4().hex
        now = _now()
        user = UserDocument(
            id=user_id,
            email=email.strip(),
            normalized_email=normalized,
            full_name=full_name.strip(),
            role=UserRole.JUDGE,
            password_hash=password_hash,
            created_at=now,
            updated_at=now,
        )
        profile = JudgeProfileDocument(
            id=user_id,
            user_id=user_id,
            display_name=full_name.strip(),
            created_at=now,
            updated_at=now,
        )
        claim_ref = self.client.collection(SupportingCollection.UNIQUE_CLAIMS.value).document(
            claim_id("user-email", normalized)
        )
        user_ref = self._user_ref(user_id)
        profile_ref = self.client.collection(Collection.JUDGES.value).document(user_id)

        def create(txn):
            existing_claim = _transaction_snapshot(txn, claim_ref)
            if existing_claim is not None and existing_claim.exists:
                raise DuplicateEmailError()
            txn.create(claim_ref, {
                "namespace": "user-email",
                "normalized_value": normalized,
                "target_id": user_id,
                "created_at": now,
            })
            txn.create(user_ref, user.to_firestore())
            txn.create(profile_ref, profile.to_firestore())

        try:
            run_transaction(self.client, create)
        except DuplicateEmailError:
            raise
        except Exception as error:
            message = str(error).lower()
            if "already exists" in message or (
                "transaction" in message
                and any(marker in message for marker in ("attempt", "contention", "aborted", "deadline"))
            ):
                raise DuplicateEmailError() from None
            raise
        return self._public_user(user)

    def _create_session(self, user: UserDocument, *, user_agent: str | None = None, ip_hash: str | None = None) -> tuple[str, str]:
        now = _now()
        session_id = uuid4().hex
        session = SessionDocument(
            id=session_id, user_id=user.id, created_at=now,
            updated_at=now, expires_at=now + timedelta(days=self.settings.session_ttl_days),
            user_agent=user_agent[:300] if user_agent else None, ip_hash=ip_hash,
        )
        self._session_ref(session_id).create(session.to_firestore())
        return session_id, self._issue_access_token(user, session)

    def _issue_access_token(self, user: UserDocument, session: SessionDocument) -> str:
        now = _now()
        payload = {
            "sub": user.id, "sid": session.id, "jti": uuid4().hex,
            "role": user.role.value, "sv": user.session_version,
            "iss": self.settings.jwt_issuer, "aud": self.settings.jwt_audience,
            "iat": now, "nbf": now,
            "exp": now + timedelta(minutes=self.settings.access_token_ttl_minutes),
        }
        return jwt.encode(payload, self.settings.jwt_signing_key, algorithm="HS256")

    def login(self, *, email: str, password: str, user_agent: str | None = None, ip_hash: str | None = None) -> tuple[dict[str, Any], str]:
        normalized = normalize_email(email)
        self._check_rate(f"login:{normalized}")
        claim = self.client.collection(SupportingCollection.UNIQUE_CLAIMS.value).document(claim_id("user-email", normalized)).get()
        if not claim.exists:
            raise InvalidCredentialsError()
        user_id = claim.to_dict().get("target_id")
        snapshot = self._user_ref(user_id).get()
        if not snapshot.exists:
            raise InvalidCredentialsError()
        user = UserDocument.from_firestore(snapshot.id, snapshot.to_dict())
        if not user.is_active:
            raise InactiveUserError()
        if not self.verify_password(password, user.password_hash):
            raise InvalidCredentialsError()
        _, token = self._create_session(user, user_agent=user_agent, ip_hash=ip_hash)
        return self._public_user(user), token

    def decode_access_token(self, token: str) -> dict[str, Any]:
        try:
            return jwt.decode(
                token, self.settings.jwt_signing_key, algorithms=["HS256"],
                issuer=self.settings.jwt_issuer, audience=self.settings.jwt_audience,
                options={"require": ["sub", "sid", "jti", "iss", "aud", "exp", "iat", "sv"]},
            )
        except jwt.PyJWTError:
            raise InvalidSessionError() from None

    def authenticate(self, token: str) -> AuthenticatedUser:
        claims = self.decode_access_token(token)
        user_snapshot = self._user_ref(claims["sub"]).get()
        session_snapshot = self._session_ref(claims["sid"]).get()
        if not user_snapshot.exists or not session_snapshot.exists:
            raise InvalidSessionError()
        user = UserDocument.from_firestore(user_snapshot.id, user_snapshot.to_dict())
        session = SessionDocument.from_firestore(session_snapshot.id, session_snapshot.to_dict())
        if (
            not user.is_active or session.user_id != user.id or session.revoked_at is not None
            or session.expires_at <= _now() or claims["sv"] != user.session_version
        ):
            raise InvalidSessionError()
        return AuthenticatedUser(user=user, session=session)

    def logout(self, authenticated: AuthenticatedUser) -> None:
        now = _now()
        ref = self._session_ref(authenticated.session.id)

        def revoke(txn):
            snapshot = _transaction_snapshot(txn, ref)
            if snapshot is None or not snapshot.exists:
                return
            current = snapshot.to_dict()
            if current.get("revoked_at") is None:
                txn.update(ref, {"revoked_at": now, "updated_at": now, "version": int(current.get("version", 1)) + 1})

        run_transaction(self.client, revoke)

    def request_password_reset(self, *, email: str) -> None:
        normalized = normalize_email(email)
        self._check_rate(f"reset:{normalized}")
        claim = self.client.collection(SupportingCollection.UNIQUE_CLAIMS.value).document(claim_id("user-email", normalized)).get()
        if not claim.exists:
            return
        user_id = claim.to_dict().get("target_id")
        user_snapshot = self._user_ref(user_id).get()
        if not user_snapshot.exists:
            return
        now = _now()
        raw = secrets.token_urlsafe(32)
        reset_id = uuid4().hex
        reset = PasswordResetTokenDocument(
            id=reset_id, user_id=user_id, token_hash=token_hash(raw),
            created_at=now, updated_at=now, expires_at=now + timedelta(minutes=self.settings.password_reset_ttl_minutes),
        )
        self.client.collection(SupportingCollection.PASSWORD_RESET_TOKENS.value).document(reset_id).create(reset.to_firestore())
        # The delivery adapter is intentionally absent. Tests may inspect this in-process
        # test-only channel; it is never returned by an API response and is not populated in production.
        if self.settings.app_env in {"development", "test"}:
            self._test_reset_tokens[normalized] = raw

    def test_reset_token(self, email: str) -> str | None:
        if self.settings.app_env == "production":
            return None
        return self._test_reset_tokens.get(normalize_email(email))

    def confirm_password_reset(self, *, raw_token: str, new_password: str) -> None:
        if not isinstance(raw_token, str) or not secrets.compare_digest(raw_token, raw_token.strip()) or len(raw_token) < 32:
            raise InvalidResetTokenError()
        password_hash = self.hash_password(new_password)
        token_digest = token_hash(raw_token)
        token_query = self.client.collection(SupportingCollection.PASSWORD_RESET_TOKENS.value).where(
            "token_hash", "==", token_digest
        ).limit(2).get()
        if len(token_query) != 1:
            raise InvalidResetTokenError()
        token_ref = token_query[0].reference
        user_ref = self._user_ref(token_query[0].to_dict().get("user_id"))
        now = _now()

        def consume(txn):
            token_snapshot = _transaction_snapshot(txn, token_ref)
            user_snapshot = _transaction_snapshot(txn, user_ref)
            if token_snapshot is None or not token_snapshot.exists or user_snapshot is None or not user_snapshot.exists:
                raise InvalidResetTokenError()
            token_data = token_snapshot.to_dict()
            if token_data.get("used_at") is not None or token_data.get("expires_at") <= now:
                raise InvalidResetTokenError()
            user_data = user_snapshot.to_dict()
            txn.update(token_ref, {"used_at": now, "updated_at": now, "version": int(token_data.get("version", 1)) + 1})
            txn.update(user_ref, {
                "password_hash": password_hash, "updated_at": now,
                "version": int(user_data.get("version", 1)) + 1,
                "session_version": int(user_data.get("session_version", 1)) + 1,
            })

        try:
            run_transaction(self.client, consume)
        except InvalidResetTokenError:
            raise
        except Exception:  # noqa: BLE001 - reset failures are intentionally generic
            raise InvalidResetTokenError() from None
