from datetime import datetime
from enum import StrEnum

from pydantic import Field, StrictBool, StrictInt

from app.models.document import MutableDocument


class AssignmentStatus(StrEnum): ACTIVE="ACTIVE"; INACTIVE="INACTIVE"
class ScoreStatus(StrEnum): DRAFT="DRAFT"; SUBMITTED="SUBMITTED"; FINALIZED="FINALIZED"
class JudgeProfileDocument(MutableDocument):
    user_id: str
    display_name: str = Field(min_length=1,max_length=160)
    active: StrictBool = True
    metadata: dict[str,str] = Field(default_factory=dict)
class JudgeAssignmentDocument(MutableDocument):
    judge_id: str
    event_id: str
    is_active: StrictBool = True
class EvaluationCriteriaDocument(MutableDocument):
    event_id: str
    criteria_version: StrictInt = Field(ge=1)
    title: str = Field(min_length=1,max_length=200)
    items: list[dict] = Field(min_length=1)
    is_active: StrictBool = True
class ScoreSubmissionDocument(MutableDocument):
    judge_id: str
    event_participation_id: str
    event_id: str
    criteria_version: StrictInt
    scores: dict[str, StrictInt] = Field(default_factory=dict)
    total_score: StrictInt = Field(default=0,ge=0)
    notes: str | None = None
    status: ScoreStatus = ScoreStatus.DRAFT
    submitted_at: datetime | None = None
