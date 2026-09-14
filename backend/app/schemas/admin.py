from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)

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


class OnSpotTeamMemberInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, max_length=80)
    participant_id: str | None = Field(default=None, min_length=1)
    new_participant: OnSpotParticipantCreateInput | None = None

    @model_validator(mode="after")
    def one_identity(self):
        if (self.participant_id is None) == (self.new_participant is None):
            raise ValueError("Choose an existing participant or enter a new participant")
        return self


class OnSpotTeamInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    members: list[OnSpotTeamMemberInput] = Field(min_length=1, max_length=100)
    leader_key: str
    roster_keys: list[str] = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def clean_team_name(cls, value):
        if not value.strip():
            raise ValueError("Team name is required")
        return value.strip()

    @model_validator(mode="after")
    def valid_roster(self):
        keys = [member.key for member in self.members]
        if len(set(keys)) != len(keys) or len(set(self.roster_keys)) != len(self.roster_keys):
            raise ValueError("Duplicate team member")
        if not set(self.roster_keys).issubset(keys) or self.leader_key not in self.roster_keys:
            raise ValueError("The roster must contain team members and include the leader")
        return self


class OnSpotRegistrationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    participant_id: str | None = Field(default=None, min_length=1)
    selected_events: list[SelectedEventInput] = Field(min_length=1, max_length=25)
    payment_method: Literal["MANUAL"] = "MANUAL"
    new_team: OnSpotTeamInput | None = None
    quoted_amount_paise: int | None = Field(default=None, ge=0, strict=True)

    @model_validator(mode="after")
    def valid_workflow(self):
        if self.new_team is None:
            if self.participant_id is None:
                raise ValueError("Select a participant or team leader")
        elif self.participant_id is not None or len(self.selected_events) != 1 or any(
            event.participation_type.value != "TEAM" or event.team_id is not None
            or event.roster_participant_ids is not None for event in self.selected_events
        ):
            raise ValueError("A new team requires one TEAM event; use draft leader and roster keys")
        return self


class OnSpotReceiptResponse(BaseModel):
    registration_number: str
    participant_name: str
    event_names: list[str]
    team_names: list[str] = []
    selected_member_count: int = 0
    amount_paise: int
    payment_status: PaymentStatus
    source: Literal["ON_SPOT"] = "ON_SPOT"
    payment_method: Literal["MANUAL"] = "MANUAL"


class OnSpotRegistrationResponse(BaseModel):
    registration: RegistrationResponse
    participant: OnSpotParticipantResponse
    receipt: OnSpotReceiptResponse
