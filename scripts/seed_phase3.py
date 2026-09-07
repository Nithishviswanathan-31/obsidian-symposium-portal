"""Explicit, idempotent Phase 3 reference seed; never automatic."""

from app.core.config import Settings
from app.db.firestore import get_firestore_client
from app.models.events import EventCapability, EventStatus
from app.services.events import EventConflictError, EventService

REFERENCE_PROJECT = "obsidian-b25e6"
CATEGORY_NAME = "Programming"
CATEGORY_DESCRIPTION = "Programming and technical events"
EVENT_CODE = "BYTE-KNIGHT"


def _validate_runtime(settings: Settings) -> None:
    if settings.app_env == "production":
        if settings.firebase_project_id != REFERENCE_PROJECT or settings.firestore_emulator_host is not None:
            raise SystemExit(f"Production reference seed requires project {REFERENCE_PROJECT} without an emulator")
        return
    if (
        settings.app_env not in {"development", "test"}
        or not settings.firestore_emulator_host
        or not settings.firebase_project_id
        or not settings.firebase_project_id.startswith("demo-")
    ):
        raise SystemExit("Development/test reference seed requires a demo Firestore emulator project")


def _validate_existing_event(event, category_id: str) -> None:
    expected = {
        "code": EVENT_CODE,
        "name": "Byte & Knight",
        "short_label": "Byte & Knight",
        "category_id": category_id,
        "capability": EventCapability.INDIVIDUAL,
        "min_team_size": None,
        "max_team_size": None,
        "fee_paise": 20_000,
        "waitlist_enabled": False,
        "registration_open": True,
        "is_active": True,
        "is_published": True,
        "status": EventStatus.OPEN,
    }
    mismatches = [key for key, value in expected.items() if getattr(event, key) != value]
    if mismatches:
        raise SystemExit("Existing BYTE-KNIGHT does not match the reference contract: " + ", ".join(mismatches))


def main() -> None:
    settings = Settings()
    _validate_runtime(settings)
    service = EventService(get_firestore_client(settings))
    category = service.categories.get_one_by_field("normalized_name", "programming")
    if category is None:
        try:
            category = service.create_category(CATEGORY_NAME, CATEGORY_DESCRIPTION)
        except EventConflictError:
            category = service.categories.get_one_by_field("normalized_name", "programming")
            if category is None:
                raise SystemExit("Programming category creation conflicted and could not be re-read") from None
    elif not category.is_active or category.name != CATEGORY_NAME or category.description != CATEGORY_DESCRIPTION:
        raise SystemExit("Existing Programming category does not match the reference contract")

    event = service.events.get_one_by_field("code", EVENT_CODE)
    if event is None:
        payload = {
            "code": EVENT_CODE,
            "name": "Byte & Knight",
            "short_label": "Byte & Knight",
            "category_id": category.id,
            "capability": EventCapability.INDIVIDUAL,
            "status": EventStatus.OPEN,
            "is_active": True,
            "is_published": True,
            "registration_open": True,
            "fee_paise": 20_000,
        }
        try:
            event = service.create_event(payload)
        except EventConflictError:
            event = service.events.get_one_by_field("code", EVENT_CODE)
            if event is None:
                raise SystemExit("BYTE-KNIGHT creation conflicted and could not be re-read") from None
    _validate_existing_event(event, category.id)
    print("REFERENCE_SEED=VERIFIED")
    print("REFERENCE_CATEGORY=Programming")
    print("REFERENCE_EVENT=BYTE-KNIGHT")


if __name__ == "__main__": main()
