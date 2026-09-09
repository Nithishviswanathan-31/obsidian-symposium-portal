from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response as RawResponse

from app.api.auth import require_admin, require_participant
from app.db.collections import Collection
from app.db.firestore import get_firestore_client
from app.schemas.results import *
from app.services.results import (
 ResultConflict,
 ResultNotFound,
 ResultService,
 ResultValidation,
)

router=APIRouter(tags=["results"])
def service(request:Request):
 s=getattr(request.app.state,"result_service",None)
 if s is None:s=ResultService(get_firestore_client(request.app.state.database._settings));request.app.state.result_service=s
 return s
def err(e):return HTTPException(409 if isinstance(e,ResultConflict) else 404 if isinstance(e,ResultNotFound) else 422,str(e))
def pub(s,r):
 event=s.client.collection(Collection.EVENTS.value).document(r.event_id).get().to_dict() or {}
 team=s.client.collection(Collection.TEAMS.value).document(r.team_id).get() if r.team_id else None
 return ResultResponse(id=r.id,event_id=r.event_id,event_code=event.get("code"),event_name=event.get("name"),event_participation_id=r.event_participation_id,participant_id=r.participant_id,team_id=r.team_id,team_name=(team.to_dict() or {}).get("name") if team is not None and team.exists else None,score=r.score,rank=r.rank,status=r.status,finalized_at=r.finalized_at,published_at=r.published_at)
@router.get("/api/v1/me/results",response_model=list[ResultResponse])
def my_results(user:Annotated[object,Depends(require_participant)],s:Annotated[ResultService,Depends(service)]):return [pub(s,r) for r in s.participant_results(user.user.id)]
@router.get("/api/v1/public/events/{event_id}/results",response_model=list[ResultResponse])
def public_results(event_id:str,s:Annotated[ResultService,Depends(service)]):return [pub(s,r) for r in s.event_results(event_id,True)]
@router.get("/api/v1/admin/results/{event_id}",response_model=list[ResultResponse])
def admin_results(event_id:str,_:Annotated[object,Depends(require_admin)],s:Annotated[ResultService,Depends(service)]):return [pub(s,r) for r in s.event_results(event_id)]
@router.post("/api/v1/admin/results/{event_id}/aggregate",response_model=list[ResultResponse])
def aggregate(event_id:str,_:Annotated[object,Depends(require_admin)],s:Annotated[ResultService,Depends(service)]):
 try:return [pub(s,r) for r in s.aggregate(event_id)]
 except ResultValidation as e:raise err(e) from None
@router.post("/api/v1/admin/results/{event_id}/finalize",response_model=list[ResultResponse])
def finalize(event_id:str,_:Annotated[object,Depends(require_admin)],s:Annotated[ResultService,Depends(service)]):
 try:return [pub(s,r) for r in s.finalize(event_id)]
 except (ResultValidation,ResultConflict) as e:raise err(e) from None
@router.post("/api/v1/admin/results/{event_id}/publish",response_model=list[ResultResponse])
def publish(event_id:str,_:Annotated[object,Depends(require_admin)],s:Annotated[ResultService,Depends(service)]):
 try:return [pub(s,r) for r in s.publish(event_id)]
 except ResultValidation as e:raise err(e) from None
def cert_response(s,c):
 event=s.client.collection(Collection.EVENTS.value).document(c.event_id).get().to_dict() or {}
 return CertificateResponse(id=c.id,certificate_identifier=c.certificate_identifier,participant_id=c.participant_id,event_id=c.event_id,event_code=event.get("code"),event_name=event.get("name"),result_id=c.result_id,certificate_type=c.certificate_type,rank=c.rank,status=c.status,is_published=c.is_published,issued_at=c.issued_at)
@router.get("/api/v1/me/certificates",response_model=list[CertificateResponse])
def certificates(user:Annotated[object,Depends(require_participant)],s:Annotated[ResultService,Depends(service)]):return [cert_response(s,c) for c in s.certificates(user.user.id)]
@router.post("/api/v1/me/certificates",response_model=CertificateResponse,status_code=201)
def create_certificate(payload:CertificateCreateInput,user:Annotated[object,Depends(require_participant)],s:Annotated[ResultService,Depends(service)]):
 try:return cert_response(s,s.create_certificate(user.user.id,payload.result_id,payload.certificate_type))
 except (ResultValidation,ResultConflict) as e:raise err(e) from None
@router.get("/api/v1/me/certificates/{certificate_id}/download")
def download(certificate_id:str,user:Annotated[object,Depends(require_participant)],s:Annotated[ResultService,Depends(service)]):
 c=s.certs.get_by_id(certificate_id)
 if not c or c.participant_id!=user.user.id or not c.is_published:raise HTTPException(404,"Certificate not found")
 event=s.client.collection(Collection.EVENTS.value).document(c.event_id).get().to_dict() or {}
 body=f"%PDF-1.4\n% OBSIDIAN\n1 0 obj<<>>endobj\n%% Certificate {c.certificate_identifier} Event {event.get('name') or c.event_id} Rank {c.rank or 'Participation'}\n%%EOF\n"
 return RawResponse(content=body.encode(),media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="{c.certificate_identifier}.pdf"'})
@router.get("/api/v1/public/certificates/{identifier}/verify",response_model=CertificateResponse)
def verify(identifier:str,s:Annotated[ResultService,Depends(service)]):
 c=s.verify_certificate(identifier)
 if not c:raise HTTPException(404,"Certificate not found")
 return cert_response(s,c)
@router.post("/api/v1/admin/certificates/{certificate_id}/publish",response_model=CertificateResponse)
def publish_cert(certificate_id:str,_:Annotated[object,Depends(require_admin)],s:Annotated[ResultService,Depends(service)]):
 try:return cert_response(s,s.publish_certificate(certificate_id))
 except ResultNotFound as e:raise err(e) from None
