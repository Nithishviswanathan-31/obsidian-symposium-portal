from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator

from app.models.registration import PaymentStatus
from app.schemas.registration import RegistrationResponse, SelectedEventInput


class DashboardResponse(BaseModel): model_config={"extra":"allow"}
class AnnouncementInput(BaseModel): title:str;message:str;is_published:bool=False


class JudgeAccountInput(BaseModel):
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


class OnSpotParticipantCreateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    full_name: str = Field(min_length=1, max_length=160)
    password: SecretStr = Field(min_length=8, max_length=128)
    contact_phone: str | None = Field(default=None, max_length=40)
    whatsapp_number: str | None = Field(default=None, max_length=40)
    college: str | None = Field(default=None, max_length=160)
    department: str | None = Field(default=None, max_length=160)
    course: str | None = Field(default=None, max_length=160)
    student_id: str | None = Field(default=None, max_length=80)
    year_of_study: int | None = Field(default=None, ge=1, le=10)
    semester: int | None = Field(default=None, ge=1, le=12)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Full name is required")
        return value


class OnSpotParticipantResponse(BaseModel):
    user_id: str
    email: EmailStr
    full_name: str
    contact_phone: str | None = None
    whatsapp_number: str | None = None
    college: str | None = None
    department: str | None = None
    course: str | None = None
    student_id: str | None = None
    year_of_study: int | None = None
    semester: int | None = None
    is_active: bool


class OnSpotRegistrationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    participant_id: str = Field(min_length=1)
    selected_events: list[SelectedEventInput] = Field(min_length=1, max_length=25)
    payment_method: Literal["MANUAL"] = "MANUAL"


class OnSpotReceiptResponse(BaseModel):
    registration_number: str
    participant_name: str
    event_names: list[str]
    team_names: list[str] = []
    selected_member_count: int = 0
    amount_paise: int
    payment_status: PaymentStatus


class OnSpotRegistrationResponse(BaseModel):
    registration: RegistrationResponse
    participant: OnSpotParticipantResponse
    receipt: OnSpotReceiptResponse
