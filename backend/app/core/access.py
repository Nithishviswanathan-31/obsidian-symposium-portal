"""Future service input contracts only. Nothing here authenticates or grants access."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class Role(StrEnum):
    PUBLIC = "PUBLIC"
    PARTICIPANT = "PARTICIPANT"
    JUDGE = "JUDGE"
    ADMIN = "ADMIN"


@dataclass(frozen=True)
class AccessContext:
    authenticated_user_id: str
    role: Role
    owner_user_ids: frozenset[str]
    event_ids: frozenset[str]
    participant_ids: frozenset[str]
    judge_assignment_ids: frozenset[str]

    def __post_init__(self) -> None:
        if (
            not isinstance(self.authenticated_user_id, str) or not self.authenticated_user_id
            or not isinstance(self.role, Role) or self.role == Role.PUBLIC
        ):
            raise ValueError("Authenticated service context requires an identified non-public principal")
        for scope in (self.owner_user_ids, self.event_ids, self.participant_ids, self.judge_assignment_ids):
            if not isinstance(scope, frozenset) or any(not isinstance(item, str) or not item for item in scope):
                raise ValueError("Scope must be an immutable set of nonempty IDs")


class AccessPolicy(Protocol):
    def require_access(
        self, context: AccessContext, *, action: str, owner_user_id: str | None = None,
        event_id: str | None = None, participant_id: str | None = None,
        judge_assignment_id: str | None = None,
    ) -> None:
        """A future policy must reject unauthorized access; no implementation exists."""
        ...
