from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response

from app.api.auth import require_admin
from app.db.collections import Collection
from app.db.firestore import get_firestore_client
from app.schemas.admin import AnnouncementInput
from app.services.admin import AdminService

router=APIRouter(prefix="/api/v1/admin",tags=["admin"])
def svc(request:Request):
 s=getattr(request.app.state,"admin_service",None)
 if s is None:s=AdminService(get_firestore_client(request.app.state.database._settings));request.app.state.admin_service=s
 return s
@router.get("/dashboard")
def dashboard(_:Annotated[object,Depends(require_admin)],s:Annotated[AdminService,Depends(svc)]):return s.dashboard()
def list_kind(kind):
 def endpoint(_:Annotated[object,Depends(require_admin)],s:Annotated[AdminService,Depends(svc)],limit:int=Query(100,ge=1,le=100)):return s.rows(kind)[:limit]
 return endpoint
for _kind in ("registrations","participants","teams","payments","attendance","judges","results","certificates"):
 router.add_api_route(f"/{_kind}",list_kind(_kind),methods=["GET"])
@router.get("/reports/{kind}.{fmt}")
def report(kind:str,fmt:str,_:Annotated[object,Depends(require_admin)],s:Annotated[AdminService,Depends(svc)]):
 if kind not in s.models and kind!="final":raise HTTPException(404,"Report not found")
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
