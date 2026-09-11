"""Validated configuration; unconfigured local processes can serve liveness only."""

import re
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    app_env: Literal["development", "test", "production"] = "development"
    cors_origins: list[str] = []
    firebase_project_id: str | None = None
    firestore_emulator_host: str | None = None
    jwt_signing_key: str | None = None
    jwt_issuer: str = "obsidian-api"
    jwt_audience: str = "obsidian-web"
    access_token_ttl_minutes: int = 15
    session_ttl_days: int = 30
    password_reset_ttl_minutes: int = 30
    password_min_length: int = 12
    auth_rate_limit_per_minute: int = 10
    payments_enabled: bool = False
    manual_payment_enabled: bool = True
    payment_provider: str | None = None
    cashfree_client_id: str | None = None
    cashfree_client_secret: str | None = None
    cashfree_environment: Literal["sandbox", "production"] = "sandbox"
    cashfree_webhook_secret: str | None = None
    cashfree_api_version: str = "2025-01-01"
    cashfree_webhook_version: str = "2025-01-01"
    cashfree_webhook_tolerance_seconds: int = 300

    @field_validator("firebase_project_id")
    @classmethod
    def validate_project_id(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", value):
            raise ValueError("Firebase project ID must be an explicit valid project identifier")
        return value

    @field_validator("firestore_emulator_host")
    @classmethod
    def validate_emulator_host(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            parsed = urlsplit("//" + value)
            valid = (
                parsed.hostname in {"127.0.0.1", "localhost", "::1"}
                and parsed.port is not None
                and 1 <= parsed.port <= 65535
                and not parsed.username and not parsed.password
                and not parsed.path and not parsed.query and not parsed.fragment
                and value == value.strip()
            )
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("Emulator host must be loopback host:port without a URL scheme")
        return value

    @model_validator(mode="after")
    def validate_firestore_mode(self) -> "Settings":
        project = self.firebase_project_id
        host = self.firestore_emulator_host
        if self.app_env == "production":
            if host is not None:
                raise ValueError("Production forbids Firestore Emulator configuration")
            if project is None or project.startswith(("demo-", "test-")):
                raise ValueError("Production requires an explicit non-demo Firebase project")
        elif project is not None or host is not None:
            if host is None or project is None or not project.startswith("demo-"):
                raise ValueError("Development/test requires a demo- project and loopback emulator")
        return self

    @model_validator(mode="after")
    def validate_authentication_config(self) -> "Settings":
        auth_values = (self.jwt_signing_key, self.jwt_issuer, self.jwt_audience)
        if self.app_env == "production" and self.jwt_signing_key is None:
            raise ValueError("Production requires JWT_SIGNING_KEY from the host secret manager")
        if self.jwt_signing_key is not None:
            if len(self.jwt_signing_key) < 32:
                raise ValueError("JWT signing key must contain at least 32 characters")
            if self.app_env == "production" and self.jwt_signing_key.startswith(("test-", "dev-")):
                raise ValueError("Production JWT signing key cannot use a test/dev value")
        elif any(value != default for value, default in zip(auth_values, (None, "obsidian-api", "obsidian-web"))):
            raise ValueError("JWT signing key is required when authentication configuration is set")
        if not 5 <= self.access_token_ttl_minutes <= 60:
            raise ValueError("Access token TTL must be between 5 and 60 minutes")
        if not 1 <= self.session_ttl_days <= 90:
            raise ValueError("Session TTL must be between 1 and 90 days")
        if not 5 <= self.password_reset_ttl_minutes <= 120:
            raise ValueError("Password reset TTL must be between 5 and 120 minutes")
        if not 8 <= self.password_min_length <= 128:
            raise ValueError("Password minimum length must be between 8 and 128")
        if not 1 <= self.auth_rate_limit_per_minute <= 60:
            raise ValueError("Authentication rate limit must be between 1 and 60")
        return self

    @model_validator(mode="after")
    def validate_payment_config(self) -> "Settings":
        if self.payment_provider == "test" and self.app_env != "test":
            raise ValueError("Test payment provider is available only in test environment")
        if self.payments_enabled and self.payment_provider == "cashfree" and (
            not self.cashfree_client_id
            or not self.cashfree_client_secret
            or not self.cashfree_webhook_secret
        ):
            raise ValueError("Cashfree configuration requires server-side credentials and webhook secret")
        if self.payment_provider not in {None, "test", "cashfree"}:
            raise ValueError("Unsupported payment provider")
        if self.cashfree_webhook_tolerance_seconds < 1:
            raise ValueError("Cashfree webhook tolerance must be positive")
        return self

    @property
    def firestore_configured(self) -> bool:
        return self.firebase_project_id is not None

    @field_validator("cors_origins")
    @classmethod
    def reject_wildcard_origins(cls, origins: list[str]) -> list[str]:
        if any("*" in origin for origin in origins):
            raise ValueError("CORS origins must be explicit; wildcards are forbidden")
        return origins

    @model_validator(mode="after")
    def validate_production_cors(self) -> "Settings":
        if self.app_env == "production":
            for origin in self.cors_origins:
                parsed = urlsplit(origin)
                if parsed.scheme != "https" or not parsed.netloc or parsed.path not in ("", "/"):
                    raise ValueError("Production CORS origins must be explicit HTTPS origins")
        return self
