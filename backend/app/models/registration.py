from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import Field, StrictBool, StrictInt

from app.models.document import MutableDocument


class RegistrationStatus(StrEnum): DRAFT="DRAFT"; PENDING_PAYMENT="PENDING_PAYMENT"; CONFIRMED="CONFIRMED"
class PaymentStatus(StrEnum): PENDING="PENDING"; PENDING_VERIFICATION="PENDING_VERIFICATION"; REJECTED="REJECTED"; PAID="PAID"; FAILED="FAILED"; CANCELLED="CANCELLED"; REFUNDED="REFUNDED"
class ParticipationType(StrEnum): INDIVIDUAL="INDIVIDUAL"; TEAM="TEAM"
class ParticipationStatus(StrEnum): ACTIVE="ACTIVE"; CANCELLED="CANCELLED"

class TeamDocument(MutableDocument):
    name: str = Field(min_length=1,max_length=120)
    owner_user_id: str
    active: StrictBool = True

class TeamMemberDocument(MutableDocument):
    team_id: str
    participant_user_id: str
    added_by_user_id: str
    active: StrictBool = True

class TeamInvitationStatus(StrEnum): PENDING="PENDING"; ACCEPTED="ACCEPTED"; REJECTED="REJECTED"

class TeamInvitationDocument(MutableDocument):
    team_id: str
    inviter_user_id: str
    invitee_user_id: str
    status: TeamInvitationStatus = TeamInvitationStatus.PENDING

class RegistrationDocument(MutableDocument):
    registration_number: str
    participant_user_id: str
    source: str = "ONLINE"
    status: RegistrationStatus = RegistrationStatus.PENDING_PAYMENT
    payment_obligation_id: str

class EventParticipationDocument(MutableDocument):
    registration_id: str
    participant_user_id: str
    event_id: str
    participation_type: ParticipationType
    team_id: str | None = None
    roster_snapshot: list[str] = Field(default_factory=list)
    status: ParticipationStatus = ParticipationStatus.ACTIVE

class PaymentObligationDocument(MutableDocument):
    manual_payment_id: str | None = None
    registration_id: str
    participant_user_id: str
    amount_paise: StrictInt = Field(ge=0)
    status: PaymentStatus = PaymentStatus.PENDING
    amount_paid_paise: StrictInt = Field(default=0, ge=0)
    currency: str = "INR"

class PaymentOrderStatus(StrEnum): CREATED="CREATED"; PAYMENT_PENDING="PAYMENT_PENDING"; PENDING_VERIFICATION="PENDING_VERIFICATION"; REJECTED="REJECTED"; PAID="PAID"; FAILED="FAILED"; CANCELLED="CANCELLED"
class PaymentOrderDocument(MutableDocument):
    obligation_id: str
    participant_user_id: str
    provider: str
    provider_order_id: str
    provider_session_id: str | None = None
    amount_paise: StrictInt = Field(ge=0)
    currency: str = "INR"
    status: PaymentOrderStatus = PaymentOrderStatus.CREATED
    provider_payment_id: str | None = None
    registration_id: str | None = None
    utr: str | None = None
    proof_id: str | None = None
    submitted_at: datetime | None = None
    verified_at: datetime | None = None
    verified_by: str | None = None
    rejection_reason: str | None = None
    receipt: dict[str, Any] | None = None
