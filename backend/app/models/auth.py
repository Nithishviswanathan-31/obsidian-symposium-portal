"""Firestore-backed authentication documents and public role contracts."""

from datetime import datetime
from enum import StrEnum

from pydantic import ConfigDict, Field, StrictBool, StrictInt, StrictStr

from app.models.document import MutableDocument


class UserRole(StrEnum):
    PARTICIPANT = "PARTICIPANT"
    JUDGE = "JUDGE"
    ADMIN = "ADMIN"


class UserDocument(MutableDocument):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    email: StrictStr
    normalized_email: StrictStr
    full_name: StrictStr = Field(min_length=1, max_length=160)
    role: UserRole = UserRole.PARTICIPANT
    is_active: StrictBool = True
    password_hash: StrictStr = Field(min_length=20)
    session_version: StrictInt = Field(default=1, ge=1)


class ParticipantDocument(MutableDocument):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    user_id: StrictStr
    college: StrictStr | None = Field(default=None, max_length=160)
    department: StrictStr | None = Field(default=None, max_length=160)
    course: StrictStr | None = Field(default=None, max_length=160)
    student_id: StrictStr | None = Field(default=None, max_length=80)
    year_of_study: StrictInt | None = Field(default=None, ge=1, le=10)
    semester: StrictInt | None = Field(default=None, ge=1, le=12)
    contact_phone: StrictStr | None = Field(default=None, max_length=40)
    whatsapp_number: StrictStr | None = Field(default=None, max_length=40)
    profile_notes: StrictStr | None = Field(default=None, max_length=500)
    is_active: StrictBool = True


class SessionDocument(MutableDocument):
    user_id: StrictStr
    expires_at: datetime
    revoked_at: datetime | None = None
    user_agent: StrictStr | None = Field(default=None, max_length=300)
    ip_hash: StrictStr | None = Field(default=None, max_length=128)


class PasswordResetTokenDocument(MutableDocument):
    user_id: StrictStr
    token_hash: StrictStr = Field(min_length=64, max_length=64)
    expires_at: datetime
    used_at: datetime | None = None
