from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.auth import require_admin, require_participant
from app.db.firestore import get_firestore_client
from app.schemas.attendance import *
from app.services.attendance import (
 AttendanceConflict,
 AttendanceNotFound,
 AttendanceService,
 NotificationService,
)

router=APIRouter(tags=["attendance-notifications"])
def services(request):
 a=getattr(request.app.state,"attendance_service",None);n=getattr(request.app.state,"notification_service",None);s=request.app.state.database._settings
 if a is None:a=AttendanceService(get_firestore_client(s));request.app.state.attendance_service=a
 if n is None:n=NotificationService(get_firestore_client(s));request.app.state.notification_service=n
 return a,n
def err(e):return HTTPException(409 if isinstance(e,AttendanceConflict) else 404,"Resource not found" if isinstance(e,AttendanceNotFound) else str(e))
@router.get("/api/v1/me/attendance",response_model=list[AttendanceResponse])
def my_attendance(user:Annotated[object,Depends(require_participant)],request:Request):return list(services(request)[0].list_for_participant(user.user.id))
@router.get("/api/v1/admin/attendance",response_model=list[AttendanceResponse])
def admin_attendance(_:Annotated[object,Depends(require_admin)],request:Request):return list(services(request)[0].list_admin())
@router.post("/api/v1/admin/attendance/check-in",response_model=AttendanceResponse)
def check_in(p:AttendanceActionInput,_:Annotated[object,Depends(require_admin)],request:Request):
 try:return services(request)[0].check_in(p.event_participation_id)
 except (AttendanceConflict,AttendanceNotFound) as e:raise err(e) from None
@router.post("/api/v1/admin/attendance/check-out",response_model=AttendanceResponse)
def check_out(p:AttendanceActionInput,_:Annotated[object,Depends(require_admin)],request:Request):
 try:return services(request)[0].check_out(p.event_participation_id)
 except (AttendanceConflict,AttendanceNotFound) as e:raise err(e) from None
@router.get("/api/v1/me/notifications",response_model=list[NotificationResponse])
def notifications(user:Annotated[object,Depends(require_participant)],request:Request):
 return [NotificationResponse(id=n.id,notification_type=n.notification_type,title=n.title,message=n.message,event_id=n.event_id,read=r.read,read_at=r.read_at,created_at=n.created_at) for n,r in services(request)[1].list_for_user(user.user.id)]
@router.post("/api/v1/me/notifications/{notification_id}/read",response_model=NotificationResponse)
def read(notification_id:str,user:Annotated[object,Depends(require_participant)],request:Request):
 try:
  n=services(request)[1];r=n.mark_read(user.user.id,notification_id);doc=n.notifications.get_by_id(notification_id);return NotificationResponse(id=doc.id,notification_type=doc.notification_type,title=doc.title,message=doc.message,event_id=doc.event_id,read=r.read,read_at=r.read_at,created_at=doc.created_at)
 except AttendanceNotFound as e:raise err(e) from None
@router.post("/api/v1/admin/notifications",response_model=NotificationResponse,status_code=201)
def create_notification(p:NotificationCreateInput,_:Annotated[object,Depends(require_admin)],request:Request):
 n=services(request)[1].create(p.notification_type,p.title,p.message,p.recipient_user_ids,p.event_id,p.dedupe_key)
 if n is None:raise HTTPException(409,"Notification already exists")
 return NotificationResponse(id=n.id,notification_type=n.notification_type,title=n.title,message=n.message,event_id=n.event_id,read=False,read_at=None,created_at=n.created_at)
