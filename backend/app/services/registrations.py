"""Participant registration and team workflows backed exclusively by Firestore."""
from datetime import UTC, datetime
from uuid import uuid4

from google.cloud.firestore_v1 import Client

from app.db.collections import Collection, SupportingCollection
from app.models.events import EventCapability, EventDocument, EventStatus
from app.models.registration import *
from app.repositories.firestore import FirestoreRepository
from app.repositories.transactions import run_transaction
from app.services.auth import claim_id

CHARGE_PAISE = 20_000
def now(): return datetime.now(UTC)
class RegistrationConflict(ValueError): pass
class RegistrationValidation(ValueError): pass
class RegistrationNotFound(LookupError): pass

class RegistrationService:
    def __init__(self, client: Client):
        self.client=client
        self.events=FirestoreRepository(client,Collection.EVENTS,EventDocument)
        self.teams=FirestoreRepository(client,Collection.TEAMS,TeamDocument)
        self.members=FirestoreRepository(client,Collection.TEAM_MEMBERS,TeamMemberDocument)
        self.registrations=FirestoreRepository(client,Collection.REGISTRATIONS,RegistrationDocument)
        self.parts=FirestoreRepository(client,Collection.EVENT_PARTICIPATIONS,EventParticipationDocument)
        self.payments=FirestoreRepository(client,Collection.PAYMENT_OBLIGATIONS,PaymentObligationDocument)
    def _ref(self,c,id): return self.client.collection(c.value).document(id)
    def _claim(self, key): return self.client.collection(SupportingCollection.REGISTRATION_CLAIMS.value).document(claim_id("registration",key))
    def create_team(self,user_id,name):
        t=TeamDocument(id=uuid4().hex,name=name.strip(),owner_user_id=user_id,created_at=now(),updated_at=now())
        m=TeamMemberDocument(id=f"{t.id}:{user_id}",team_id=t.id,participant_user_id=user_id,added_by_user_id=user_id,created_at=t.created_at,updated_at=t.updated_at)
        def work(tx): tx.create(self._ref(Collection.TEAMS,t.id),t.to_firestore()); tx.create(self._ref(Collection.TEAM_MEMBERS,m.id),m.to_firestore())
        run_transaction(self.client,work); return t
    def list_teams(self,user_id):
        page=self.teams.bounded_list(limit=100)
        return tuple(t for t in page.items if t.owner_user_id==user_id)
    def team(self,user_id,team_id):
        t=self.teams.get_by_id(team_id)
        if t is None or t.owner_user_id!=user_id: raise RegistrationNotFound()
        return t
    def team_members(self,team_id): return self.members.bounded_filtered_list(filters=(("team_id",team_id),),limit=100).items
    def add_member(self,user_id,team_id,participant_id):
        self.team(user_id,team_id)
        if self.client.collection(Collection.PARTICIPANTS.value).document(participant_id).get().exists is False: raise RegistrationValidation("Participant not found")
        mid=f"{team_id}:{participant_id}"; ref=self._ref(Collection.TEAM_MEMBERS,mid); t=now()
        def work(tx):
            snapshot = next(tx.get(ref), None)
            if snapshot is not None and snapshot.exists: raise RegistrationConflict("Participant is already a team member")
            tx.create(ref,TeamMemberDocument(id=mid,team_id=team_id,participant_user_id=participant_id,added_by_user_id=user_id,created_at=t,updated_at=t).to_firestore())
        run_transaction(self.client,work)
    def remove_member(self,user_id,team_id,participant_id):
        self.team(user_id,team_id)
        if participant_id==user_id: raise RegistrationValidation("Team owner cannot be removed")
        ref=self._ref(Collection.TEAM_MEMBERS,f"{team_id}:{participant_id}")
        if not ref.get().exists: raise RegistrationNotFound()
        ref.delete()
    def create_registration(self,user_id,selected,source="ONLINE"):
        if len({s.event_code.strip().upper() for s in selected})!=len(selected): raise RegistrationConflict("Duplicate event selection")
        resolved=[]; roster=[]
        for s in selected:
            event=self.events.get_one_by_field("code",s.event_code.strip().upper())
            if event is None or not event.is_active or not event.is_published or not event.registration_open or event.status!=EventStatus.OPEN: raise RegistrationValidation("Event is not available for registration")
            if event.capability==EventCapability.INDIVIDUAL:
                if s.participation_type.value!="INDIVIDUAL" or s.team_id: raise RegistrationValidation("Individual event cannot use a team")
                snapshot=[user_id]; team_id=None
            else:
                if s.participation_type.value!="TEAM" or not s.team_id: raise RegistrationValidation("Team event requires a team")
                team=self.team(user_id,s.team_id); members=list(self.team_members(team.id)); ids=[m.participant_user_id for m in members if m.active]
                if user_id not in ids: raise RegistrationValidation("Participant must belong to the team")
                if event.min_team_size is None or len(ids)<event.min_team_size or (event.max_team_size and len(ids)>event.max_team_size): raise RegistrationValidation("Team size is outside event bounds")
                snapshot=ids; team_id=team.id
            resolved.append((event,s.participation_type,team_id,snapshot)); roster.extend(snapshot)
        if source not in {"ONLINE", "ON_SPOT"}: raise RegistrationValidation("Unsupported registration source")
        t=now(); reg_id=uuid4().hex; payment_id=uuid4().hex; number=f"OBS-{t:%Y%m%d}-{uuid4().hex[:8].upper()}"; reg=RegistrationDocument(id=reg_id,registration_number=number,participant_user_id=user_id,source=source,payment_obligation_id=payment_id,created_at=t,updated_at=t); payment=PaymentObligationDocument(id=payment_id,registration_id=reg_id,participant_user_id=user_id,amount_paise=CHARGE_PAISE*len(resolved),created_at=t,updated_at=t)
        refs=[self._claim(f"{user_id}:{e.id}") for e,_,_,_ in resolved]; reg_ref=self._ref(Collection.REGISTRATIONS,reg_id); pay_ref=self._ref(Collection.PAYMENT_OBLIGATIONS,payment_id)
        def work(tx):
            for ref in refs:
                snapshot = next(tx.get(ref), None)
                if snapshot is not None and snapshot.exists: raise RegistrationConflict("Participant is already registered for an event")
            for (event,ptype,team_id,snapshot),claim in zip(resolved,refs): tx.create(claim,{"participant_user_id":user_id,"event_id":event.id,"registration_id":reg_id,"created_at":t})
            tx.create(reg_ref,reg.to_firestore()); tx.create(pay_ref,payment.to_firestore())
            for event,ptype,team_id,snapshot in resolved:
                p=EventParticipationDocument(id=uuid4().hex,registration_id=reg_id,participant_user_id=user_id,event_id=event.id,participation_type=ptype,team_id=team_id,roster_snapshot=snapshot,created_at=t,updated_at=t)
                tx.create(self._ref(Collection.EVENT_PARTICIPATIONS,p.id),p.to_firestore())
        run_transaction(self.client,work); return reg
    def _detail(self,user_id,reg):
        payment=self.payments.get_by_id(reg.payment_obligation_id); page=self.parts.bounded_filtered_list(filters=(("registration_id",reg.id),),limit=100)
        return reg,payment,page.items
    def list_registrations(self,user_id): return tuple(r for r in self.registrations.bounded_list(limit=100).items if r.participant_user_id==user_id)
    def get_registration(self,user_id,reg_id):
        r=self.registrations.get_by_id(reg_id)
        if r is None or r.participant_user_id!=user_id: raise RegistrationNotFound()
        return self._detail(user_id,r)
