from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field

from app.models.events import EventCapability, EventStatus


class CategoryInput(BaseModel):
    name: str = Field(min_length=1, max_length=120); description: str | None = None
class CategoryResponse(CategoryInput):
    model_config = ConfigDict(from_attributes=True)
    id: str; normalized_name: str; is_active: bool; created_at: datetime; updated_at: datetime; version: int
class EventInput(BaseModel):
    code: str; name: str; short_label: str; category_id: str; capability: EventCapability
    min_team_size: int | None = Field(default=None, ge=1); max_team_size: int | None = Field(default=None, ge=1)
    fee_paise: int = 20000; capacity: int | None = Field(default=None, ge=1); waitlist_enabled: bool = False
    registration_open: bool = False; is_active: bool = False; is_published: bool = False; status: EventStatus = EventStatus.DRAFT
    description: str | None = None; eligibility: str | None = None; environment: str | None = None; duration: str | None = None; submission_deadline: str | None = None; mechanics: str | None = None; rules: str | None = None; restrictions: str | None = None; judging: str | None = None
class EventResponse(EventInput):
    id: str; created_at: datetime; updated_at: datetime; version: int
class StatusInput(BaseModel): status: EventStatus
class VenueInput(BaseModel):
    name: str = Field(min_length=1, max_length=160); description: str | None = Field(default=None, max_length=2000); capacity: int | None = Field(default=None, ge=1); is_active: bool = True
class VenueResponse(VenueInput):
    id: str; normalized_name: str; created_at: datetime; updated_at: datetime; version: int
class ScheduleInput(BaseModel):
    event_id: str; venue_id: str; event_date: date; start_time: time; end_time: time; room_or_hall: str
    lunch_interval: str | None = None; snack_interval: str | None = None; is_published: bool = False
class ScheduleResponse(ScheduleInput):
    id: str; created_at: datetime; updated_at: datetime; version: int
    venue_name: str | None = None
