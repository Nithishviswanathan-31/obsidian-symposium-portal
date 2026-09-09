from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.auth import get_auth_service, require_admin, require_judge
from app.db.collections import Collection
from app.db.firestore import get_firestore_client
from app.schemas.admin import JudgeAccountInput
from app.schemas.auth import UserResponse
from app.schemas.judging import *
from app.services.auth import AuthError, AuthService, DuplicateEmailError
from app.services.judging import (
 JudgingConflict,
 JudgingNotFound,
 JudgingService,
 JudgingValidation,
)

router=APIRouter(tags=["judging"])
def service(request:Request):
 s=getattr(request.app.state,"judging_service",None)
 if s is None:s=JudgingService(get_firestore_client(request.app.state.database._settings));request.app.state.judging_service=s
 return s
def err(e):return HTTPException(409 if isinstance(e,JudgingConflict) else 404 if isinstance(e,JudgingNotFound) else 422,str(e))
def assignment_response(s,a):
 event=s.client.collection(Collection.EVENTS.value).document(a.event_id).get().to_dict() or {}
 return AssignmentResponse(id=a.id,judge_id=a.judge_id,event_id=a.event_id,event_code=event.get("code"),event_name=event.get("name"),is_active=a.is_active,created_at=a.created_at,updated_at=a.updated_at,version=a.version)
@router.get("/api/v1/judge/profile",response_model=JudgeProfileResponse)
def profile(user:Annotated[object,Depends(require_judge)],s:Annotated[JudgingService,Depends(service)]):
 try:return s.profile(user.user.id)
 except JudgingValidation as e:raise err(e) from None
@router.get("/api/v1/judge/assignments",response_model=list[AssignmentResponse])
def judge_assignments(user:Annotated[object,Depends(require_judge)],s:Annotated[JudgingService,Depends(service)]):return [assignment_response(s,a) for a in s.list_assignments(user.user.id)]
@router.post("/api/v1/admin/judging/judges",response_model=UserResponse,status_code=201)
def create_judge_account(payload:JudgeAccountInput, _:Annotated[object,Depends(require_admin)],auth:Annotated[AuthService,Depends(get_auth_service)]):
 try:
  return UserResponse.model_validate(auth.create_judge(email=str(payload.email),full_name=payload.full_name,password=payload.password.get_secret_value()))
 except DuplicateEmailError:
  raise HTTPException(409,"An account with this email already exists") from None
 except (AuthError,ValueError):
  raise HTTPException(422,"Invalid Judge account data") from None
@router.get("/api/v1/admin/judging/judges",response_model=list[JudgeProfileResponse])
def judges(_:Annotated[object,Depends(require_admin)],s:Annotated[JudgingService,Depends(service)]):return list(s.profiles.bounded_list(limit=100).items)
@router.get("/api/v1/admin/judging/assignments",response_model=list[AssignmentResponse])
def assignments(_:Annotated[object,Depends(require_admin)],s:Annotated[JudgingService,Depends(service)]):return [assignment_response(s,a) for a in s.list_assignments()]
@router.post("/api/v1/admin/judging/assignments",response_model=AssignmentResponse,status_code=201)
def assign(payload:AssignmentInput,_:Annotated[object,Depends(require_admin)],s:Annotated[JudgingService,Depends(service)]):
 try:return assignment_response(s,s.create_assignment(payload.judge_id,payload.event_id))
 except (JudgingConflict,JudgingValidation) as e:raise err(e) from None
@router.patch("/api/v1/admin/judging/assignments/{assignment_id}",response_model=AssignmentResponse)
def change_assignment(assignment_id:str,payload:dict,_:Annotated[object,Depends(require_admin)],s:Annotated[JudgingService,Depends(service)]):
 try:return assignment_response(s,s.set_assignment(assignment_id,bool(payload.get("is_active"))))
 except JudgingNotFound as e:raise err(e) from None
@router.post("/api/v1/admin/judging/events/{event_id}/criteria",response_model=CriteriaResponse)
def criteria(event_id:str,payload:CriteriaInput,_:Annotated[object,Depends(require_admin)],s:Annotated[JudgingService,Depends(service)]):
 try:return s.create_criteria(event_id,payload.title,payload.items)
 except JudgingValidation as e:raise err(e) from None
@router.get("/api/v1/judge/events/{event_id}/criteria",response_model=CriteriaResponse)
def judge_criteria(event_id:str,user:Annotated[object,Depends(require_judge)],s:Annotated[JudgingService,Depends(service)]):
 try:
  s.require_scope(user.user.id,event_id);c=s.active_criteria(event_id)
  if not c:raise JudgingNotFound()
  return c
 except (JudgingNotFound,JudgingValidation) as e:raise err(e) from None
@router.get("/api/v1/judge/events/{event_id}/participants")
def participants(event_id:str,user:Annotated[object,Depends(require_judge)],s:Annotated[JudgingService,Depends(service)]):
 try:
  rows=[]
  for item in s.participants(user.user.id,event_id):
   user_doc=s.client.collection(Collection.USERS.value).document(item.participant_user_id).get().to_dict() or {}
   team=s.client.collection(Collection.TEAMS.value).document(item.team_id).get().to_dict() if item.team_id else {}
   rows.append({"id":item.id,"event_id":item.event_id,"participant_id":item.participant_user_id,"participant_name":user_doc.get("full_name"),"team_name":team.get("name") if team else None,"roster_snapshot":item.roster_snapshot})
  return rows
 except (JudgingNotFound,JudgingValidation) as e:raise err(e) from None
@router.get("/api/v1/judge/score-submissions/{participation_id}",response_model=ScoreResponse|None)
def get_score(participation_id:str,user:Annotated[object,Depends(require_judge)],s:Annotated[JudgingService,Depends(service)]):
 try:return s.get_score(user.user.id,participation_id)
 except JudgingNotFound as e:raise err(e) from None
@router.put("/api/v1/judge/score-submissions/{participation_id}",response_model=ScoreResponse)
def save_score(participation_id:str,payload:ScoreInput,user:Annotated[object,Depends(require_judge)],s:Annotated[JudgingService,Depends(service)]):
 try:return s.score(user.user.id,participation_id,payload)
 except (JudgingConflict,JudgingNotFound,JudgingValidation) as e:raise err(e) from None
@router.post("/api/v1/judge/score-submissions/{participation_id}/submit",response_model=ScoreResponse)
def submit_score(participation_id:str,payload:ScoreInput,user:Annotated[object,Depends(require_judge)],s:Annotated[JudgingService,Depends(service)]):
 try:return s.score(user.user.id,participation_id,payload,True)
 except (JudgingConflict,JudgingNotFound,JudgingValidation) as e:raise err(e) from None
