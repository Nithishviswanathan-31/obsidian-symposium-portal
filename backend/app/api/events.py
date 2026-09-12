from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.api.auth import require_admin
from app.db.firestore import get_firestore_client
from app.schemas.events import (
    CategoryInput,
    CategoryResponse,
    EventInput,
    EventPatchInput,
    EventResponse,
    ScheduleInput,
    ScheduleResponse,
    StatusInput,
    VenueInput,
    VenueResponse,
)
from app.services.events import (
    EventConflictError,
    EventNotFoundError,
    EventService,
    EventValidationError,
)


def get_event_service(request: Request) -> EventService:
    service = getattr(request.app.state, "event_service", None)
    if service is None:
        service = EventService(get_firestore_client(request.app.state.database._settings)); request.app.state.event_service = service
    return service

def _error(exc):
    if isinstance(exc, EventConflictError): return HTTPException(409, str(exc))
    if isinstance(exc, EventNotFoundError): return HTTPException(404, "Resource not found")
    return HTTPException(422, str(exc))

def _public_schedule_response(item, service: EventService) -> ScheduleResponse:
    venue = service.get_venue(item.venue_id)
    return ScheduleResponse.model_validate({**item.model_dump(), "venue_name": venue.name if venue else None})

public_router = APIRouter(prefix="/api/v1/public", tags=["public-events"])
admin_router = APIRouter(prefix="/api/v1/admin", tags=["admin-events"])

@public_router.get("/events", response_model=list[EventResponse])
def public_events(service: Annotated[EventService, Depends(get_event_service)], limit: int = Query(25, ge=1, le=100)):
    return list(service.list_public_events(limit=limit).items)
@public_router.get("/events/{event_code}", response_model=EventResponse)
def public_event(event_code: str, service: Annotated[EventService, Depends(get_event_service)]):
    item = service.get_public_event(event_code)
    if item is None: raise HTTPException(404, "Event not found")
    return item
@public_router.get("/schedule", response_model=list[ScheduleResponse])
def public_schedule(service: Annotated[EventService, Depends(get_event_service)], limit: int = Query(25, ge=1, le=100)):
    return [_public_schedule_response(item, service) for item in service.list_schedules(public=True, limit=limit).items]
@public_router.get("/schedules", response_model=list[ScheduleResponse], include_in_schema=False)
def public_schedules_alias(service: Annotated[EventService, Depends(get_event_service)], limit: int = Query(25, ge=1, le=100)):
    return [_public_schedule_response(item, service) for item in service.list_schedules(public=True, limit=limit).items]

@admin_router.get("/events", response_model=list[EventResponse])
def admin_events(_: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)], limit: int = Query(25, ge=1, le=100)):
    return list(service.list_admin_events(limit=limit).items)
@admin_router.post("/events", response_model=EventResponse, status_code=201)
def create_event(payload: EventInput, _: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]):
    try: return service.create_event(payload.model_dump())
    except (EventConflictError, EventValidationError) as exc: raise _error(exc) from None
@admin_router.get("/events/{event_id}", response_model=EventResponse)
def get_event(event_id: str, _: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]):
    item = service.get_event(event_id)
    if item is None: raise HTTPException(404, "Resource not found")
    return item
@admin_router.put("/events/{event_id}", response_model=EventResponse)
def update_event(event_id: str, payload: EventInput, _: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]):
    try: return service.update_event(event_id, payload.model_dump())
    except (EventConflictError, EventNotFoundError, EventValidationError) as exc: raise _error(exc) from None
@admin_router.patch("/events/{event_id}", response_model=EventResponse)
def patch_event(event_id: str, payload: EventPatchInput, _: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]):
    try: return service.update_event(event_id, payload.model_dump(exclude_unset=True))
    except (EventConflictError, EventNotFoundError, EventValidationError) as exc: raise _error(exc) from None

@admin_router.patch("/events/{event_id}/status", response_model=EventResponse)
def status_event(event_id: str, payload: StatusInput, _: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]):
    try: return service.set_event_status(event_id, payload.status)
    except (EventConflictError, EventNotFoundError, EventValidationError) as exc: raise _error(exc) from None

@admin_router.post("/event-categories", response_model=CategoryResponse, status_code=201)
def create_category(payload: CategoryInput, _: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]):
    try: return service.create_category(payload.name, payload.description)
    except EventConflictError as exc: raise _error(exc) from None
@admin_router.get("/event-categories", response_model=list[CategoryResponse])
def categories(_: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]): return list(service.list_categories().items)
@admin_router.put("/event-categories/{category_id}", response_model=CategoryResponse)
def update_category(category_id: str, payload: CategoryInput, _: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]):
    try: return service.update_category(category_id, payload.model_dump())
    except EventNotFoundError as exc: raise _error(exc) from None

@admin_router.get("/venues", response_model=list[VenueResponse])
def venues(_: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]): return list(service.list_venues().items)
@admin_router.post("/venues", response_model=VenueResponse, status_code=201)
def create_venue(payload: VenueInput, _: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]):
    try: return service.create_venue(payload.model_dump())
    except EventConflictError as exc: raise _error(exc) from None
@admin_router.get("/venues/{venue_id}", response_model=VenueResponse)
def get_venue(venue_id: str, _: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]):
    item=service.get_venue(venue_id)
    if item is None: raise HTTPException(404,"Resource not found")
    return item
@admin_router.put("/venues/{venue_id}", response_model=VenueResponse)
def update_venue(venue_id: str, payload: VenueInput, _: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]):
    try: return service.update_venue(venue_id, payload.model_dump())
    except (EventConflictError, EventNotFoundError, EventValidationError) as exc: raise _error(exc) from None

@admin_router.get("/schedules", response_model=list[ScheduleResponse])
def schedules(_: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]): return list(service.list_schedules().items)
@admin_router.post("/schedules", response_model=ScheduleResponse, status_code=201)
def create_schedule(payload: ScheduleInput, _: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]):
    try: return service.create_schedule(payload.model_dump())
    except EventValidationError as exc: raise _error(exc) from None
@admin_router.put("/schedules/{schedule_id}", response_model=ScheduleResponse)
def update_schedule(schedule_id: str, payload: ScheduleInput, _: Annotated[object, Depends(require_admin)], service: Annotated[EventService, Depends(get_event_service)]):
    try: return service.update_schedule(schedule_id, payload.model_dump())
    except (EventNotFoundError, EventValidationError) as exc: raise _error(exc) from None
