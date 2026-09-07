import hashlib
from datetime import UTC, datetime

from google.api_core.exceptions import AlreadyExists
from google.cloud.firestore_v1 import Client

from app.db.collections import Collection
from app.models.judging import ScoreStatus, ScoreSubmissionDocument
from app.models.registration import EventParticipationDocument
from app.models.results import *
from app.repositories.firestore import FirestoreRepository


class ResultConflict(ValueError):pass
class ResultNotFound(LookupError):pass
class ResultValidation(ValueError):pass
def now():return datetime.now(UTC)
class ResultService:
 def __init__(self,client:Client):
  self.client=client;self.parts=FirestoreRepository(client,Collection.EVENT_PARTICIPATIONS,EventParticipationDocument);self.scores=FirestoreRepository(client,Collection.SCORE_SUBMISSIONS,ScoreSubmissionDocument);self.results=FirestoreRepository(client,Collection.EVENT_RESULTS,ResultDocument);self.ties=FirestoreRepository(client,Collection.RESULT_TIES,ResultTieDocument);self.certs=FirestoreRepository(client,Collection.CERTIFICATES,CertificateDocument)
 def _ref(self,c,i):return self.client.collection(c.value).document(i)
 def aggregate(self,event_id):
  parts=self.parts.bounded_filtered_list(filters=(("event_id",event_id),),limit=100).items; rows=[]
  for p in parts:
   scores=self.scores.bounded_filtered_list(filters=(("event_participation_id",p.id),),limit=100).items; submitted=[s for s in scores if s.status in {ScoreStatus.SUBMITTED,ScoreStatus.FINALIZED}]
   if not submitted: raise ResultValidation("Incomplete score set")
   existing=self.results.get_by_id(p.id)
   if existing and existing.status in {ResultStatus.FINALIZED,ResultStatus.PUBLISHED}: rows.append((p,existing.score,[])); continue
   total=sum(s.total_score for s in submitted); rows.append((p,total,submitted))
  rows.sort(key=lambda x:(-x[1],x[0].id));t=now();out=[];previous=None;rank=0
  for index,(p,total,submitted) in enumerate(rows,1):
   if previous!=total:rank=index;previous=total
   rid=p.id;old=self.results.get_by_id(rid)
   if old and old.status in {ResultStatus.FINALIZED,ResultStatus.PUBLISHED}: out.append(old); continue
   d=ResultDocument(id=rid,event_id=event_id,event_participation_id=p.id,participant_id=p.participant_user_id,team_id=p.team_id,score=total,rank=rank,status=ResultStatus.AGGREGATED,score_snapshot={"scores":[s.model_dump(mode="json") for s in submitted]},created_at=old.created_at if old else t,updated_at=t,version=(old.version+1 if old else 1));self._ref(Collection.EVENT_RESULTS,rid).set(d.to_firestore());out.append(d)
  ties={}
  for r in out:ties.setdefault(r.rank,[]).append(r.id)
  for rank,ids in ties.items():
   if len(ids)>1:self._ref(Collection.RESULT_TIES,f"{event_id}:rank:{rank}").set(ResultTieDocument(id=f"{event_id}:rank:{rank}",event_id=event_id,result_ids=ids,tie_rank=rank,created_at=t,updated_at=t).to_firestore())
  return tuple(out)
 def event_results(self,event_id,public=False):
  page=self.results.bounded_filtered_list(filters=(("event_id",event_id),),limit=100);return tuple(r for r in page.items if not public or (r.status==ResultStatus.PUBLISHED))
 def finalize(self,event_id):
  rows=self.aggregate(event_id)
  if not rows:raise ResultValidation("No results to finalize")
  t=now()
  for r in rows:
   if r.status==ResultStatus.PUBLISHED:continue
   d=r.model_copy(update={"status":ResultStatus.FINALIZED,"finalized_at":r.finalized_at or t,"updated_at":t,"version":r.version+1});self._ref(Collection.EVENT_RESULTS,r.id).set(d.to_firestore())
  return self.event_results(event_id)
 def publish(self,event_id):
  rows=self.event_results(event_id)
  if not rows or any(r.status not in {ResultStatus.FINALIZED,ResultStatus.PUBLISHED} for r in rows):raise ResultValidation("Results must be finalized")
  t=now()
  for r in rows:
   d=r.model_copy(update={"status":ResultStatus.PUBLISHED,"published_at":r.published_at or t,"updated_at":t,"version":r.version+1});self._ref(Collection.EVENT_RESULTS,r.id).set(d.to_firestore())
  return self.event_results(event_id)
 def participant_results(self,user_id):return tuple(r for r in self.results.bounded_list(limit=100).items if r.participant_id==user_id and r.status==ResultStatus.PUBLISHED)
 def create_certificate(self,user_id,result_id,ctype):
  r=self.results.get_by_id(result_id)
  if not r or r.participant_id!=user_id or r.status!=ResultStatus.PUBLISHED:raise ResultValidation("Published result required")
  ident=hashlib.sha256(f"{user_id}:{r.event_id}:{ctype}:{result_id}".encode()).hexdigest()[:20].upper();cid=f"{user_id}:{r.event_id}:{ctype}:{result_id}";ref=self._ref(Collection.CERTIFICATES,cid);existing=ref.get()
  if existing.exists:return self.certs.get_by_id(cid)
  t=now();d=CertificateDocument(id=cid,certificate_identifier=f"OBS-{ident}",participant_id=user_id,event_id=r.event_id,result_id=result_id,certificate_type=ctype,rank=r.rank,status=CertificateStatus.CREATED,is_published=False,issued_at=t,created_at=t,updated_at=t)
  try:ref.create(d.to_firestore())
  except AlreadyExists:return self.certs.get_by_id(cid)
  return d
 def publish_certificate(self,cid):
  c=self.certs.get_by_id(cid)
  if not c:raise ResultNotFound()
  d=c.model_copy(update={"status":CertificateStatus.PUBLISHED,"is_published":True,"updated_at":now(),"version":c.version+1});self._ref(Collection.CERTIFICATES,cid).set(d.to_firestore());return d
 def certificates(self,user_id):return tuple(c for c in self.certs.bounded_list(limit=100).items if c.participant_id==user_id)
 def verify_certificate(self,identifier):
  c=self.certs.get_one_by_field("certificate_identifier",identifier)
  if not c or not c.is_published:return None
  return c
