from datetime import datetime

from pydantic import BaseModel, Field

from app.models.registration import (
    ParticipationType,
    PaymentStatus,
    RegistrationStatus,
    TeamInvitationStatus,
)


class SelectedEventInput(BaseModel):
    event_code: str
    participation_type: ParticipationType
    team_id: str | None = None
    roster_participant_ids: list[str] | None = None
class RegistrationCreateInput(BaseModel):
    selected_events: list[SelectedEventInput] = Field(min_length=1,max_length=25)
class TeamCreateInput(BaseModel): name: str = Field(min_length=1,max_length=120)
class TeamUpdateInput(BaseModel): name: str = Field(min_length=1,max_length=120)
class TeamMemberInput(BaseModel): participant_id: str
class TeamMemberResponse(BaseModel):
    participant_id: str; active: bool; display_name: str | None = None; email: str | None = None
    college: str | None = None; department: str | None = None; course: str | None = None
    student_id: str | None = None; is_current_user: bool = False
class TeamResponse(BaseModel):
    id: str; name: str; owner_user_id: str; owner_name: str | None = None; is_owner: bool = False; active: bool; members: list[TeamMemberResponse]
    created_at: datetime; updated_at: datetime; version: int
class TeamParticipantResponse(BaseModel):
    participant_id: str; full_name: str; email: str; college: str | None = None; department: str | None = None
    course: str | None = None; student_id: str | None = None; contact_phone: str | None = None
    invite_state: str = "AVAILABLE"; can_invite: bool = True
class TeamInvitationCreateInput(BaseModel): invitee_user_id: str = Field(min_length=1)
class TeamInvitationResponse(BaseModel):
    id: str; team_id: str; team_name: str; inviter_user_id: str; inviter_name: str
    invitee_user_id: str; status: TeamInvitationStatus; created_at: datetime; updated_at: datetime; version: int
class PaymentSummary(BaseModel): id: str; amount_paise: int; amount_paid_paise: int = 0; status: PaymentStatus
class ParticipationResponse(BaseModel):
    id: str; event_id: str; event_code: str | None = None; event_name: str | None = None
    participation_type: ParticipationType; team_id: str|None; team_name: str | None = None
    roster_snapshot: list[str]; roster_names: list[str] = []; roster_count: int = 0; status: str
class RegistrationResponse(BaseModel):
    id: str; registration_number: str; participant_user_id: str; status: RegistrationStatus
    payment: PaymentSummary; participations: list[ParticipationResponse]
    payments_enabled: bool = True
    participant_name: str | None = None; participant_email: str | None = None
    college: str | None = None; department: str | None = None; course: str | None = None
    student_id: str | None = None; year_of_study: int | None = None; semester: int | None = None
    created_at: datetime; updated_at: datetime; version: int
