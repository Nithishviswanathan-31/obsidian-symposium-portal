"""Pydantic document conventions, not persistence or ORM models."""

from datetime import UTC, datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    field_validator,
    model_validator,
)

Paise = Annotated[StrictInt, Field(ge=0)]
ScoreUnits = StrictInt


def validate_document_id(value: str) -> str:
    if (
        not isinstance(value, str) or not value or value in {".", ".."}
        or "/" in value or len(value.encode("utf-8")) > 1500
        or (value.startswith("__") and value.endswith("__"))
    ):
        raise ValueError("A stable nonempty Firestore document ID is required")
    return value


class MutableDocument(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    id: str
    schema_version: Annotated[StrictInt, Field(ge=1)] = 1
    created_at: datetime
    updated_at: datetime
    version: Annotated[StrictInt, Field(ge=1)] = 1

    @field_validator("id")
    @classmethod
    def valid_id(cls, value: str) -> str:
        return validate_document_id(value)

    @field_validator("created_at", "updated_at", mode="before")
    @classmethod
    def utc_timestamp(cls, value: datetime) -> datetime:
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Firestore timestamps must be timezone-aware datetime values")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def timestamp_order(self) -> "MutableDocument":
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot precede created_at")
        return self

    def to_firestore(self) -> dict:
        """The document path is authoritative for id; do not duplicate it in the body."""
        return self.model_dump(mode="python", exclude={"id"})

    @classmethod
    def from_firestore(cls, document_id: str, data: dict) -> "MutableDocument":
        if "id" in data:
            raise ValueError("Stored document data must not shadow the document path ID")
        return cls.model_validate({**data, "id": document_id})
