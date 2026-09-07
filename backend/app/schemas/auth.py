"""Public authentication contracts. Secret-bearing fields are request-only."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator

from app.models.auth import UserRole


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=160)
    password: SecretStr = Field(min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Full name is required")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=128)


class LogoutResponse(BaseModel):
    message: str = "Logged out"


class PasswordResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=32, max_length=512)
    new_password: SecretStr = Field(min_length=8, max_length=128)


class PasswordResetResponse(BaseModel):
    message: str = "If the account exists, reset instructions will be sent."


class UserResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AuthResponse(BaseModel):
    user: UserResponse


class MeResponse(BaseModel):
    user: UserResponse


class ParticipantResponse(BaseModel):
    user_id: str
    college: str | None = None
    course: str | None = None
    year_of_study: int | None = None
    contact_phone: str | None = None
    profile_notes: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
