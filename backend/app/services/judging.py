from datetime import UTC, datetime

from google.cloud.firestore_v1 import Client

from app.db.collections import Collection
from app.models.auth import UserRole
from app.models.judging import *
from app.models.registration import EventParticipationDocument
from app.repositories.firestore import FirestoreRepository
from app.repositories.transactions import run_transaction


class JudgingConflict(ValueError): pass
class JudgingNotFound(LookupError): pass
class JudgingValidation(ValueError): pass
def _now():return datetime.now(UTC)
class JudgingService:
 def __init__(self,client:Client):
  self.client=client;self.profiles=FirestoreRepository(client,Collection.JUDGES,JudgeProfileDocument);self.assignments=FirestoreRepository(client,Collection.JUDGE_ASSIGNMENTS,JudgeAssignmentDocument);self.criteria=FirestoreRepository(client,Collection.EVALUATION_CRITERIA,EvaluationCriteriaDocument);self.parts=FirestoreRepository(client,Collection.EVENT_PARTICIPATIONS,EventParticipationDocument);self.scores=FirestoreRepository(client,Collection.SCORE_SUBMISSIONS,ScoreSubmissionDocument)
 def _ref(self,c,i):return self.client.collection(c.value).document(i)
 def profile(self,user_id,display_name=None):
  old=self.profiles.get_by_id(user_id)
  if old:return old
  if self._ref(Collection.USERS,user_id).get().to_dict().get("role")!=UserRole.JUDGE.value:raise JudgingValidation("Judge role required")
  t=_now();d=JudgeProfileDocument(id=user_id,user_id=user_id,display_name=display_name or "Judge",created_at=t,updated_at=t);self._ref(Collection.JUDGES,user_id).create(d.to_firestore());return d
 def create_assignment(self,judge_id,event_id):
  if self.profiles.get_by_id(judge_id) is None or self._ref(Collection.EVENTS,event_id).get().exists is False:raise JudgingValidation("Judge and event are required")
  i=f"{judge_id}:{event_id}";ref=self._ref(Collection.JUDGE_ASSIGNMENTS,i);t=_now()
  def work(tx):
   snapshot = next(tx.get(ref), None)
   if snapshot is not None and snapshot.exists:raise JudgingConflict("Assignment already exists")
   tx.create(ref,JudgeAssignmentDocument(id=i,judge_id=judge_id,event_id=event_id,created_at=t,updated_at=t).to_firestore())
  run_transaction(self.client,work);return self.assignments.get_by_id(i)
 def list_assignments(self,judge_id=None):
  page=self.assignments.bounded_list(limit=100);return tuple(a for a in page.items if judge_id is None or a.judge_id==judge_id)
 def set_assignment(self,assignment_id,active):
  a=self.assignments.get_by_id(assignment_id)
  if not a:raise JudgingNotFound()
  d=a.model_copy(update={"is_active":active,"updated_at":_now(),"version":a.version+1});self._ref(Collection.JUDGE_ASSIGNMENTS,assignment_id).set(d.to_firestore());return d
 def require_scope(self,judge_id,event_id):
  a=self.assignments.get_by_id(f"{judge_id}:{event_id}")
  if not a or not a.is_active:raise JudgingNotFound()
  return a
 def create_criteria(self,event_id,title,items):
  if not self._ref(Collection.EVENTS,event_id).get().exists:raise JudgingValidation("Event not found")
  existing=list(self.criteria.bounded_filtered_list(filters=(("event_id",event_id),),limit=100).items);version=max((c.criteria_version for c in existing),default=0)+1;t=_now();i=f"{event_id}:v{version}"
  def work(tx):
   for c in existing:
    if c.is_active:tx.update(self._ref(Collection.EVALUATION_CRITERIA,c.id),{"is_active":False,"updated_at":t,"version":c.version+1})
   tx.create(self._ref(Collection.EVALUATION_CRITERIA,i),EvaluationCriteriaDocument(id=i,event_id=event_id,criteria_version=version,title=title,items=items,created_at=t,updated_at=t).to_firestore())
  run_transaction(self.client,work);return self.criteria.get_by_id(i)
 def active_criteria(self,event_id):
  return next((c for c in self.criteria.bounded_filtered_list(filters=(("event_id",event_id),),limit=100).items if c.is_active),None)
 def participants(self,judge_id,event_id):
  self.require_scope(judge_id,event_id);return self.parts.bounded_filtered_list(filters=(("event_id",event_id),),limit=100).items
 def score(self,judge_id,participation_id,data,submit=False):
  part=self.parts.get_by_id(participation_id)
  if not part:raise JudgingNotFound()
  self.require_scope(judge_id,part.event_id);criteria=self.active_criteria(part.event_id)
  if not criteria:raise JudgingValidation("Active criteria not configured")
  allowed={str(i.get("id")):i for i in criteria.items}
  if set(data.scores)-set(allowed):raise JudgingValidation("Unknown criterion")
  for cid,value in data.scores.items():
   maximum=int(allowed[cid].get("maximum_score",0));
   if value<0 or value>maximum:raise JudgingValidation("Score is outside criterion range")
  if submit and set(data.scores)!=set(allowed):raise JudgingValidation("All criteria are required")
  total=sum(int(value)*int(allowed[cid].get("weight",1)) for cid,value in data.scores.items())
  sid=f"{judge_id}:{participation_id}:v{criteria.criteria_version}";old=self.scores.get_by_id(sid)
  if old and old.status in {ScoreStatus.SUBMITTED,ScoreStatus.FINALIZED}:raise JudgingConflict("Submitted score is immutable")
  t=_now();d=ScoreSubmissionDocument(id=sid,judge_id=judge_id,event_participation_id=participation_id,event_id=part.event_id,criteria_version=criteria.criteria_version,scores=data.scores,total_score=total,notes=data.notes,status=ScoreStatus.SUBMITTED if submit else ScoreStatus.DRAFT,submitted_at=t if submit else None,created_at=old.created_at if old else t,updated_at=t,version=(old.version+1 if old else 1));self._ref(Collection.SCORE_SUBMISSIONS,sid).set(d.to_firestore());return d
 def get_score(self,judge_id,participation_id):
  part=self.parts.get_by_id(participation_id)
  if not part:raise JudgingNotFound()
  self.require_scope(judge_id,part.event_id);c=self.active_criteria(part.event_id);return self.scores.get_by_id(f"{judge_id}:{participation_id}:v{c.criteria_version}") if c else None
