"""Firestore document models for the Phase 3 event foundation."""
from datetime import date, time
from enum import StrEnum
from typing import Annotated

from pydantic import Field, StrictBool, StrictInt, field_validator, model_validator

from app.models.document import MutableDocument


class EventCapability(StrEnum):
    INDIVIDUAL = "INDIVIDUAL"
    TEAM = "TEAM"

class EventStatus(StrEnum):
    DRAFT = "DRAFT"
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    INACTIVE = "INACTIVE"

def _code(value: str) -> str:
    value = value.strip().upper()
    if not value or not all(ch.isalnum() or ch == "-" for ch in value) or value.startswith("-") or value.endswith("-"):
        raise ValueError("Code must contain only letters, numbers and hyphens")
    return value

class EventCategoryDocument(MutableDocument):
    name: str = Field(min_length=1, max_length=120)
    normalized_name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    is_active: StrictBool = True

class EventDocument(MutableDocument):
    code: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=200)
    short_label: str = Field(min_length=1, max_length=100)
    category_id: str
    capability: EventCapability
    min_team_size: Annotated[StrictInt, Field(ge=1)] | None = None
    max_team_size: Annotated[StrictInt, Field(ge=1)] | None = None
    fee_paise: Annotated[StrictInt, Field(ge=0)] = 20000
    capacity: Annotated[StrictInt, Field(ge=1)] | None = None
    waitlist_enabled: StrictBool = False
    registration_open: StrictBool = False
    is_active: StrictBool = False
    is_published: StrictBool = False
    status: EventStatus = EventStatus.DRAFT
    description: str | None = Field(default=None, max_length=5000)
    eligibility: str | None = Field(default=None, max_length=5000)
    environment: str | None = Field(default=None, max_length=5000)
    duration: str | None = Field(default=None, max_length=5000)
    submission_deadline: str | None = Field(default=None, max_length=5000)
    mechanics: str | None = Field(default=None, max_length=5000)
    rules: str | None = Field(default=None, max_length=5000)
    restrictions: str | None = Field(default=None, max_length=5000)
    judging: str | None = Field(default=None, max_length=5000)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str: return _code(value)

    @model_validator(mode="after")
    def validate_event(self) -> "EventDocument":
        if self.fee_paise != 20000: raise ValueError("Event fee must be 20000 paise")
        if self.capability == EventCapability.INDIVIDUAL:
            if (self.min_team_size is None) != (self.max_team_size is None):
                raise ValueError("Individual events require matching team bounds")
            if self.min_team_size is not None and (self.min_team_size != 1 or self.max_team_size != 1):
                raise ValueError("Individual events require team bounds of 1")
        elif self.capability == EventCapability.TEAM:
            if self.min_team_size is None or self.max_team_size is None or self.max_team_size < self.min_team_size:
                raise ValueError("Team events require valid team size bounds")
        if self.code == "BYTE-KNIGHT" and self.capability != EventCapability.INDIVIDUAL:
            raise ValueError("BYTE-KNIGHT is always an individual event")
        return self

class VenueDocument(MutableDocument):
    name: str = Field(min_length=1, max_length=160)
    normalized_name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    capacity: Annotated[StrictInt, Field(ge=1)] | None = None
    is_active: StrictBool = True

class ScheduleDocument(MutableDocument):
    event_id: str
    venue_id: str
    event_date: date
    start_time: time
    end_time: time
    room_or_hall: str = Field(min_length=1, max_length=120)
    lunch_interval: str | None = Field(default=None, max_length=120)
    snack_interval: str | None = Field(default=None, max_length=120)
    is_published: StrictBool = False

    @model_validator(mode="after")
    def valid_time_range(self) -> "ScheduleDocument":
        if self.start_time >= self.end_time: raise ValueError("Schedule start_time must precede end_time")
        return self

    def to_firestore(self) -> dict:
        data = super().to_firestore()
        data["event_date"] = self.event_date.isoformat()
        data["start_time"] = self.start_time.isoformat()
        data["end_time"] = self.end_time.isoformat()
        return data
