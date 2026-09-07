from datetime import datetime

from pydantic import BaseModel, Field

from app.models.registration import ParticipationType, PaymentStatus, RegistrationStatus


class SelectedEventInput(BaseModel):
    event_code: str
    participation_type: ParticipationType
    team_id: str | None = None
class RegistrationCreateInput(BaseModel):
    selected_events: list[SelectedEventInput] = Field(min_length=1,max_length=25)
class TeamCreateInput(BaseModel): name: str = Field(min_length=1,max_length=120)
class TeamMemberInput(BaseModel): participant_id: str
class TeamMemberResponse(BaseModel): participant_id: str; active: bool
class TeamResponse(BaseModel):
    id: str; name: str; owner_user_id: str; active: bool; members: list[TeamMemberResponse]
    created_at: datetime; updated_at: datetime; version: int
class PaymentSummary(BaseModel): id: str; amount_paise: int; status: PaymentStatus
class ParticipationResponse(BaseModel):
    id: str; event_id: str; participation_type: ParticipationType; team_id: str|None; roster_snapshot: list[str]; status: str
class RegistrationResponse(BaseModel):
    id: str; registration_number: str; participant_user_id: str; status: RegistrationStatus
    payment: PaymentSummary; participations: list[ParticipationResponse]
    created_at: datetime; updated_at: datetime; version: int
