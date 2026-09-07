from datetime import UTC, datetime
from uuid import uuid4

from google.cloud.firestore_v1 import Client

from app.db.collections import Collection, SupportingCollection
from app.models.attendance import *
from app.models.registration import EventParticipationDocument
from app.repositories.firestore import FirestoreRepository
from app.repositories.transactions import run_transaction
from app.services.auth import claim_id


class AttendanceConflict(ValueError):pass
class AttendanceNotFound(LookupError):pass
class AttendanceValidation(ValueError):pass
def now():return datetime.now(UTC)
class AttendanceService:
 def __init__(self,client:Client):
  self.client=client;self.records=FirestoreRepository(client,Collection.ATTENDANCE,AttendanceDocument);self.parts=FirestoreRepository(client,Collection.EVENT_PARTICIPATIONS,EventParticipationDocument)
 def ref(self,i):return self.client.collection(Collection.ATTENDANCE.value).document(i)
 def get(self,pid):return self.records.get_by_id(pid)
 def _transition(self,pid,action):
  p=self.parts.get_by_id(pid)
  if not p:raise AttendanceNotFound()
  ref=self.ref(pid);t=now()
  def work(tx):
   snap=next(tx.get(ref),None);d=snap.to_dict() if snap else None
   if action=="in":
    if d and d.get("checked_in"):raise AttendanceConflict("Already checked in")
    if d and d.get("checked_out"):raise AttendanceConflict("Checked out attendance is immutable")
    if not d: tx.create(ref,AttendanceDocument(id=pid,event_participation_id=pid,participant_id=p.participant_user_id,event_id=p.event_id,team_id=p.team_id,checked_in=True,checked_in_at=t,created_at=t,updated_at=t).to_firestore())
    else:tx.update(ref,{"checked_in":True,"checked_in_at":t,"updated_at":t,"version":d.get("version",1)+1})
   else:
    if not d or not d.get("checked_in"):raise AttendanceConflict("Check-in required")
    if d.get("checked_out"):raise AttendanceConflict("Already checked out")
    tx.update(ref,{"checked_out":True,"checked_out_at":t,"updated_at":t,"version":d.get("version",1)+1})
  run_transaction(self.client,work);return self.get(pid)
 def check_in(self,pid):return self._transition(pid,"in")
 def check_out(self,pid):return self._transition(pid,"out")
 def list_for_participant(self,user_id):return tuple(a for a in self.records.bounded_list(limit=100).items if a.participant_id==user_id)
 def list_admin(self,limit=100):return self.records.bounded_list(limit=limit).items

class NotificationService:
 def __init__(self,client:Client):self.client=client;self.notifications=FirestoreRepository(client,Collection.NOTIFICATIONS,NotificationDocument);self.recipients=FirestoreRepository(client,Collection.NOTIFICATION_RECIPIENTS,NotificationRecipientDocument)
 def create(self,notification_type,title,message,users,event_id=None,dedupe_key=None):
  key=dedupe_key or uuid4().hex;claim=self.client.collection(SupportingCollection.UNIQUE_CLAIMS.value).document(claim_id("notification",key));t=now();nid=uuid4().hex;ref=self.client.collection(Collection.NOTIFICATIONS.value).document(nid)
  def work(tx):
   snapshot = next(tx.get(claim), None)
   if snapshot is not None and snapshot.exists:return None
   tx.create(claim,{"target_id":nid,"created_at":t});tx.create(ref,NotificationDocument(id=nid,notification_type=notification_type,title=title,message=message,event_id=event_id,created_at=t,updated_at=t).to_firestore())
   for u in set(users):tx.create(self.client.collection(Collection.NOTIFICATION_RECIPIENTS.value).document(f"{nid}:{u}"),NotificationRecipientDocument(id=f"{nid}:{u}",notification_id=nid,user_id=u,created_at=t,updated_at=t).to_firestore())
   return nid
  result=run_transaction(self.client,work);return self.notifications.get_by_id(result) if result else None
 def list_for_user(self,user_id):
  rec=self.recipients.bounded_filtered_list(filters=(("user_id",user_id),),limit=100).items;out=[]
  for r in rec:
   n=self.notifications.get_by_id(r.notification_id)
   if n:out.append((n,r))
  return tuple(out)
 def mark_read(self,user_id,nid):
  ref=self.client.collection(Collection.NOTIFICATION_RECIPIENTS.value).document(f"{nid}:{user_id}");s=ref.get()
  if not s.exists:raise AttendanceNotFound()
  d=s.to_dict()
  if not d.get("read"):ref.update({"read":True,"read_at":now(),"updated_at":now(),"version":d.get("version",1)+1})
  return self.recipients.get_by_id(ref.id)
