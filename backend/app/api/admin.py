from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response

from app.api.auth import get_auth_service, require_admin
from app.api.payments import service as payment_service
from app.api.registrations import team_response
from app.db.collections import Collection
from app.db.firestore import get_firestore_client
from app.schemas.admin import (
 AnnouncementInput,
 OnSpotParticipantCreateInput,
 OnSpotParticipantResponse,
 OnSpotRegistrationInput,
 OnSpotRegistrationResponse,
)
from app.schemas.payments import PaymentAvailabilityResponse
from app.schemas.registration import TeamResponse
from app.services.admin import AdminService
from app.services.auth import AuthService
from app.services.on_spot import (
 OnSpotConflict,
 OnSpotNotFound,
 OnSpotService,
 OnSpotUnavailable,
 OnSpotValidation,
)
from app.services.payments import PaymentService
from app.services.registrations import RegistrationService

router=APIRouter(prefix="/api/v1/admin",tags=["admin"])
def svc(request:Request):
 s=getattr(request.app.state,"admin_service",None)
 if s is None:s=AdminService(get_firestore_client(request.app.state.database._settings));request.app.state.admin_service=s
 return s


def on_spot_svc(
    request: Request,
    auth: Annotated[AuthService, Depends(get_auth_service)],
    payments: Annotated[PaymentService, Depends(payment_service)],
):
    item = getattr(request.app.state, "on_spot_service", None)
    if item is None:
        client = get_firestore_client(request.app.state.database._settings)
        registrations = RegistrationService(client)
        item = OnSpotService(client, auth, registrations, payments)
        request.app.state.on_spot_service = item
    return item
@router.get("/dashboard")
def dashboard(_:Annotated[object,Depends(require_admin)],s:Annotated[AdminService,Depends(svc)]):return s.dashboard()
def list_kind(kind):
 def endpoint(_:Annotated[object,Depends(require_admin)],s:Annotated[AdminService,Depends(svc)],limit:int=Query(100,ge=1,le=100)):return s.rows(kind)[:limit]
 return endpoint
for _kind in ("registrations","participants","teams","payments","attendance","judges","results","certificates"):
 router.add_api_route(f"/{_kind}",list_kind(_kind),methods=["GET"])
@router.get("/payments/status", response_model=PaymentAvailabilityResponse)
def payment_status(_:Annotated[object,Depends(require_admin)],request:Request):
 return PaymentAvailabilityResponse(payments_enabled=request.app.state.database._settings.payments_enabled)
@router.get("/reports/{kind}.{fmt}")
def report(kind:str,fmt:str,_:Annotated[object,Depends(require_admin)],s:Annotated[AdminService,Depends(svc)]):
 if kind not in s.models and kind not in s.report_aliases and kind!="final":raise HTTPException(404,"Report not found")
 if kind=="final":kind="registrations"
 if fmt=="csv":return Response(s.csv_bytes(kind),media_type="text/csv",headers={"Content-Disposition":f'attachment; filename="{kind}.csv"'})
 if fmt=="xlsx":return Response(s.xlsx_bytes(kind),media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
 if fmt=="pdf":return Response(s.pdf_bytes(kind),media_type="application/pdf")
 raise HTTPException(422,"Unsupported report format")
@router.post("/announcements")
def announcement(p:AnnouncementInput,user:Annotated[object,Depends(require_admin)],request:Request):
 from datetime import UTC, datetime
 from uuid import uuid4
 d={"title":p.title,"message":p.message,"is_published":p.is_published,"created_at":datetime.now(UTC),"updated_at":datetime.now(UTC),"version":1};client=get_firestore_client(request.app.state.database._settings);ref=client.collection(Collection.ANNOUNCEMENTS.value).document(uuid4().hex);ref.create(d);client.collection(Collection.AUDIT_LOGS.value).document(uuid4().hex).create({"actor_user_id":user.user.id,"action":"ANNOUNCEMENT_CREATE","entity_type":"announcement","entity_id":ref.id,"metadata":{"published":p.is_published},"created_at":datetime.now(UTC)});return {"id":ref.id,**d}
@router.get("/audit-logs")
def audit_logs(_:Annotated[object,Depends(require_admin)],request:Request):return [s.to_dict() for s in get_firestore_client(request.app.state.database._settings).collection(Collection.AUDIT_LOGS.value).order_by("created_at").limit(100).stream()]


def on_spot_error(error: Exception) -> HTTPException:
    if isinstance(error, OnSpotUnavailable):
        return HTTPException(503, str(error))
    if isinstance(error, OnSpotNotFound):
        return HTTPException(404, "Resource not found")
    if isinstance(error, OnSpotConflict):
        return HTTPException(409, str(error))
    return HTTPException(422, str(error))


@router.get("/on-spot/participants", response_model=list[OnSpotParticipantResponse])
def search_on_spot_participants(
    _: Annotated[object, Depends(require_admin)],
    service: Annotated[OnSpotService, Depends(on_spot_svc)],
    query: str = Query(min_length=2, max_length=120),
    limit: int = Query(20, ge=1, le=50),
):
    return service.search_participants(query, limit)


@router.post("/on-spot/participants", response_model=OnSpotParticipantResponse, status_code=201)
def create_on_spot_participant(
    payload: OnSpotParticipantCreateInput,
    user: Annotated[object, Depends(require_admin)],
    service: Annotated[OnSpotService, Depends(on_spot_svc)],
):
    try:
        return service.create_participant(payload, user.user.id)
    except (OnSpotConflict, OnSpotNotFound, OnSpotValidation) as error:
        raise on_spot_error(error) from None


@router.get("/on-spot/participants/{participant_id}/teams", response_model=list[TeamResponse])
def list_on_spot_teams(
    participant_id: str,
    _: Annotated[object, Depends(require_admin)],
    service: Annotated[OnSpotService, Depends(on_spot_svc)],
):
    try:
        teams = service.participant_teams(participant_id)
        return [team_response(service.registrations, team, participant_id) for team in teams]
    except (OnSpotNotFound, OnSpotConflict, OnSpotValidation, OnSpotUnavailable) as error:
        raise on_spot_error(error) from None


@router.post("/on-spot/registrations", response_model=OnSpotRegistrationResponse, status_code=201)
def create_on_spot_registration(
    payload: OnSpotRegistrationInput,
    user: Annotated[object, Depends(require_admin)],
    service: Annotated[OnSpotService, Depends(on_spot_svc)],
):
    try:
        return service.submit(payload, user.user.id)
    except (OnSpotNotFound, OnSpotConflict, OnSpotValidation, OnSpotUnavailable) as error:
        raise on_spot_error(error) from None


@router.post("/on-spot/registrations/quote")
def quote_on_spot_registration(
    payload: OnSpotRegistrationInput,
    user: Annotated[object, Depends(require_admin)],
    service: Annotated[OnSpotService, Depends(on_spot_svc)],
):
    try:
        return service.submit(payload, user.user.id, quote=True)
    except (OnSpotNotFound, OnSpotConflict, OnSpotValidation, OnSpotUnavailable) as error:
        raise on_spot_error(error) from None
