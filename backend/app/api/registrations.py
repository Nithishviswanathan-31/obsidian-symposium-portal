from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.auth import require_participant
from app.db.firestore import get_firestore_client
from app.schemas.registration import *
from app.services.registrations import (
    RegistrationConflict,
    RegistrationNotFound,
    RegistrationService,
    RegistrationValidation,
)

router=APIRouter(prefix="/api/v1/me",tags=["participant-registrations"])
team_router=APIRouter(prefix="/api/v1",tags=["participant-teams"])
def get_service(request:Request):
    service=getattr(request.app.state,"registration_service",None)
    if service is None: service=RegistrationService(get_firestore_client(request.app.state.database._settings)); request.app.state.registration_service=service
    return service
def err(e):
    if isinstance(e,RegistrationConflict): return HTTPException(409,str(e))
    if isinstance(e,RegistrationNotFound): return HTTPException(404,"Resource not found")
    return HTTPException(422,str(e))
def team_response(service,t,user_id):
    owner=service._user_summary(t.owner_user_id)
    return TeamResponse(id=t.id,name=t.name,owner_user_id=t.owner_user_id,owner_name=owner["full_name"],is_owner=t.owner_user_id==user_id,active=t.active,members=[TeamMemberResponse(participant_id=m.participant_user_id,active=m.active,display_name=service._user_summary(m.participant_user_id)["full_name"],email=service._user_summary(m.participant_user_id)["email"]) for m in service.team_members(t.id)],created_at=t.created_at,updated_at=t.updated_at,version=t.version)

def invitation_response(service, invitation):
    team=service.teams.get_by_id(invitation.team_id)
    if team is None: raise HTTPException(404,"Resource not found")
    inviter=service._user_summary(invitation.inviter_user_id)
    return TeamInvitationResponse(id=invitation.id,team_id=team.id,team_name=team.name,inviter_user_id=invitation.inviter_user_id,inviter_name=inviter["full_name"],invitee_user_id=invitation.invitee_user_id,status=invitation.status,created_at=invitation.created_at,updated_at=invitation.updated_at,version=invitation.version)
@router.post("/teams",response_model=TeamResponse,status_code=201)
def create_team(payload:TeamCreateInput,user:Annotated[object,Depends(require_participant)],service:Annotated[RegistrationService,Depends(get_service)]):
    try: return team_response(service,service.create_team(user.user.id,payload.name),user.user.id)
    except (RegistrationConflict,RegistrationValidation) as e: raise err(e) from None
@router.get("/teams",response_model=list[TeamResponse])
def list_teams(user:Annotated[object,Depends(require_participant)],service:Annotated[RegistrationService,Depends(get_service)]): return [team_response(service,t,user.user.id) for t in service.list_teams(user.user.id)]
@router.get("/teams/{team_id}",response_model=TeamResponse)
def get_team(team_id:str,user:Annotated[object,Depends(require_participant)],service:Annotated[RegistrationService,Depends(get_service)]):
    try:return team_response(service,service.team(user.user.id,team_id),user.user.id)
    except RegistrationNotFound as e:raise err(e) from None
@router.post("/teams/{team_id}/members",status_code=204)
def add_member(team_id:str,payload:TeamMemberInput,user:Annotated[object,Depends(require_participant)],service:Annotated[RegistrationService,Depends(get_service)]):
    try: service.add_member(user.user.id,team_id,payload.participant_id)
    except (RegistrationNotFound,RegistrationConflict,RegistrationValidation) as e:raise err(e) from None

@router.get("/team-participants",response_model=list[TeamParticipantResponse])
def search_team_participants(query:str,user:Annotated[object,Depends(require_participant)],service:Annotated[RegistrationService,Depends(get_service)]):
    return service.search_participants(user.user.id,query)

@team_router.post("/teams/{team_id}/invitations",response_model=TeamInvitationResponse,status_code=201)
def create_invitation(team_id:str,payload:TeamInvitationCreateInput,user:Annotated[object,Depends(require_participant)],service:Annotated[RegistrationService,Depends(get_service)]):
    try:
        invitation=service.create_invitation(user.user.id,team_id,payload.invitee_user_id)
        return invitation_response(service, invitation)
    except (RegistrationNotFound,RegistrationConflict,RegistrationValidation) as e:raise err(e) from None

@team_router.get("/team-invitations",response_model=list[TeamInvitationResponse])
def list_invitations(user:Annotated[object,Depends(require_participant)],service:Annotated[RegistrationService,Depends(get_service)]):
    result=[]
    for invitation in service.list_invitations(user.user.id):
        team=service.teams.get_by_id(invitation.team_id)
        if team is None: continue
        inviter=service._user_summary(invitation.inviter_user_id)
        result.append(TeamInvitationResponse(id=invitation.id,team_id=team.id,team_name=team.name,inviter_user_id=invitation.inviter_user_id,inviter_name=inviter["full_name"],invitee_user_id=invitation.invitee_user_id,status=invitation.status,created_at=invitation.created_at,updated_at=invitation.updated_at,version=invitation.version))
    return result

@team_router.post("/team-invitations/{invitation_id}/accept",response_model=TeamInvitationResponse)
def accept_invitation(invitation_id:str,user:Annotated[object,Depends(require_participant)],service:Annotated[RegistrationService,Depends(get_service)]):
    try: invitation=service.accept_invitation(user.user.id,invitation_id)
    except (RegistrationNotFound,RegistrationConflict,RegistrationValidation) as e:raise err(e) from None
    return invitation_response(service, invitation)

@team_router.post("/team-invitations/{invitation_id}/reject",response_model=TeamInvitationResponse)
def reject_invitation(invitation_id:str,user:Annotated[object,Depends(require_participant)],service:Annotated[RegistrationService,Depends(get_service)]):
    try: invitation=service.reject_invitation(user.user.id,invitation_id)
    except (RegistrationNotFound,RegistrationConflict,RegistrationValidation) as e:raise err(e) from None
    return invitation_response(service, invitation)
@router.delete("/teams/{team_id}/members/{participant_id}",status_code=204)
def remove_member(team_id:str,participant_id:str,user:Annotated[object,Depends(require_participant)],service:Annotated[RegistrationService,Depends(get_service)]):
    try: service.remove_member(user.user.id,team_id,participant_id)
    except (RegistrationNotFound,RegistrationValidation) as e:raise err(e) from None
@router.post("/registrations",response_model=RegistrationResponse,status_code=201)
def create_registration(payload:RegistrationCreateInput,user:Annotated[object,Depends(require_participant)],service:Annotated[RegistrationService,Depends(get_service)]):
    try:
        r=service.create_registration(user.user.id,payload.selected_events); reg,pay,parts=service.get_registration(user.user.id,r.id)
        return RegistrationResponse(id=reg.id,registration_number=reg.registration_number,participant_user_id=reg.participant_user_id,status=reg.status,payment=PaymentSummary(id=pay.id,amount_paise=pay.amount_paise,status=pay.status),participations=[ParticipationResponse(id=p.id,event_id=p.event_id,participation_type=p.participation_type,team_id=p.team_id,roster_snapshot=p.roster_snapshot,status=p.status) for p in parts],created_at=reg.created_at,updated_at=reg.updated_at,version=reg.version)
    except (RegistrationConflict,RegistrationValidation) as e: raise err(e) from None
def response(service,user_id,r):
    reg,pay,parts=service.get_registration(user_id,r.id)
    return RegistrationResponse(id=reg.id,registration_number=reg.registration_number,participant_user_id=reg.participant_user_id,status=reg.status,payment=PaymentSummary(id=pay.id,amount_paise=pay.amount_paise,status=pay.status),participations=[ParticipationResponse(id=p.id,event_id=p.event_id,participation_type=p.participation_type,team_id=p.team_id,roster_snapshot=p.roster_snapshot,status=p.status) for p in parts],created_at=reg.created_at,updated_at=reg.updated_at,version=reg.version)
@router.get("/registrations",response_model=list[RegistrationResponse])
def list_registrations(user:Annotated[object,Depends(require_participant)],service:Annotated[RegistrationService,Depends(get_service)]): return [response(service,user.user.id,r) for r in service.list_registrations(user.user.id)]
@router.get("/registrations/{registration_id}",response_model=RegistrationResponse)
def get_registration(registration_id:str,user:Annotated[object,Depends(require_participant)],service:Annotated[RegistrationService,Depends(get_service)]):
    try:return response(service,user.user.id,service.get_registration(user.user.id,registration_id)[0])
    except RegistrationNotFound as e:raise err(e) from None
