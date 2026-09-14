"""Participant registration and team workflows backed exclusively by Firestore."""
from datetime import UTC, datetime
from uuid import uuid4

from google.cloud.firestore_v1 import Client

from app.core.pricing import EVENT_FEE_PAISE as CHARGE_PAISE
from app.db.collections import Collection, SupportingCollection
from app.models.auth import ParticipantDocument, UserDocument, UserRole
from app.models.events import EventCapability, EventDocument, EventStatus
from app.models.registration import *
from app.repositories.firestore import FirestoreRepository
from app.repositories.transactions import run_transaction
from app.services.auth import claim_id


def now(): return datetime.now(UTC)
class RegistrationConflict(ValueError): pass
class RegistrationValidation(ValueError): pass
class RegistrationNotFound(LookupError): pass
def calculate_registration_amount_paise(rosters): return CHARGE_PAISE * sum(len(roster) for roster in rosters)

class RegistrationService:
    def __init__(self, client: Client, payments_enabled: bool = True):
        self.client=client
        self.payments_enabled=payments_enabled
        self.events=FirestoreRepository(client,Collection.EVENTS,EventDocument)
        self.teams=FirestoreRepository(client,Collection.TEAMS,TeamDocument)
        self.members=FirestoreRepository(client,Collection.TEAM_MEMBERS,TeamMemberDocument)
        self.invitations=FirestoreRepository(client,Collection.TEAM_INVITATIONS,TeamInvitationDocument)
        self.participants=FirestoreRepository(client,Collection.PARTICIPANTS,ParticipantDocument)
        self.users=FirestoreRepository(client,Collection.USERS,UserDocument)
        self.registrations=FirestoreRepository(client,Collection.REGISTRATIONS,RegistrationDocument)
        self.parts=FirestoreRepository(client,Collection.EVENT_PARTICIPATIONS,EventParticipationDocument)
        self.payments=FirestoreRepository(client,Collection.PAYMENT_OBLIGATIONS,PaymentObligationDocument)
    def _ref(self,c,id): return self.client.collection(c.value).document(id)
    def _claim(self, key): return self.client.collection(SupportingCollection.REGISTRATION_CLAIMS.value).document(claim_id("registration",key))
    def _membership_claim(self, participant_id): return self.client.collection(SupportingCollection.TEAM_MEMBERSHIP_CLAIMS.value).document(claim_id("team-membership", participant_id))
    def _invitation_claim(self, team_id, invitee_id): return self.client.collection(SupportingCollection.UNIQUE_CLAIMS.value).document(claim_id("team-invitation", f"{team_id}:{invitee_id}"))
    def _user_summary(self, user_id):
        user = self.users.get_by_id(user_id)
        return {"full_name": user.full_name, "email": user.email} if user else {"full_name": "Unknown participant", "email": ""}
    def _active_membership(self, participant_id):
        return tuple(member for member in self.members.bounded_filtered_list(filters=(("participant_user_id", participant_id),), limit=100).items if member.active)
    def create_team(self,user_id,name):
        if self._active_membership(user_id): raise RegistrationConflict("Participant already belongs to an active team")
        if not name.strip(): raise RegistrationValidation("Team name is required")
        t=TeamDocument(id=uuid4().hex,name=name.strip(),owner_user_id=user_id,created_at=now(),updated_at=now())
        m=TeamMemberDocument(id=f"{t.id}:{user_id}",team_id=t.id,participant_user_id=user_id,added_by_user_id=user_id,created_at=t.created_at,updated_at=t.updated_at)
        claim=self._membership_claim(user_id)
        def work(tx):
            claim_snapshot=next(tx.get(claim), None)
            if claim_snapshot is not None and claim_snapshot.exists: raise RegistrationConflict("Participant already belongs to an active team")
            tx.create(claim,{"participant_user_id":user_id,"team_id":t.id,"created_at":t.created_at})
            tx.create(self._ref(Collection.TEAMS,t.id),t.to_firestore()); tx.create(self._ref(Collection.TEAM_MEMBERS,m.id),m.to_firestore())
        run_transaction(self.client,work); return t
    def update_team(self,user_id,team_id,name):
        team=self.team_owner(user_id,team_id)
        if not name.strip(): raise RegistrationValidation("Team name is required")
        updated=team.model_copy(update={"name":name.strip(),"updated_at":now(),"version":team.version+1})
        self._ref(Collection.TEAMS,team_id).set(updated.to_firestore())
        return updated
    def deactivate_team(self,user_id,team_id):
        team=self.team_owner(user_id,team_id)
        members=list(self.team_members(team_id))
        timestamp=now()
        team_ref=self._ref(Collection.TEAMS,team_id)
        member_refs=[self._ref(Collection.TEAM_MEMBERS,member.id) for member in members if member.active]
        claim_refs=[self._membership_claim(member.participant_user_id) for member in members if member.active]
        def work(tx):
            snapshot=next(tx.get(team_ref),None)
            if snapshot is None or not snapshot.exists or not snapshot.to_dict().get("active",True):
                raise RegistrationConflict("Team is no longer active")
            tx.update(team_ref,{"active":False,"updated_at":timestamp,"version":team.version+1})
            for member_ref,claim_ref,member in zip(member_refs,claim_refs,[item for item in members if item.active]):
                tx.update(member_ref,{"active":False,"updated_at":timestamp,"version":member.version+1})
                tx.delete(claim_ref)
        run_transaction(self.client,work)
        return self.teams.get_by_id(team_id)
    def list_teams(self,user_id):
        # Keep this to one equality filter. The production index plan intentionally
        # covers the participant lookup; active is a small, server-side state filter.
        page=self.members.bounded_filtered_list(filters=(("participant_user_id", user_id),), limit=100)
        ids={member.team_id for member in page.items if member.active}
        return tuple(team for team in self.teams.bounded_list(limit=100).items if team.id in ids and team.active)
    def team(self,user_id,team_id):
        t=self.teams.get_by_id(team_id)
        if t is None or not t.active or not self._member_is_active(team_id,user_id): raise RegistrationNotFound()
        return t
    def team_owner(self,user_id,team_id):
        t=self.teams.get_by_id(team_id)
        if t is None or not t.active or t.owner_user_id!=user_id: raise RegistrationNotFound()
        return t
    def _member_is_active(self,team_id,user_id):
        member=self.members.get_by_id(f"{team_id}:{user_id}")
        return member is not None and member.active
    def team_members(self,team_id): return self.members.bounded_filtered_list(filters=(("team_id",team_id),),limit=100).items
    def add_member(self,user_id,team_id,participant_id):
        self.team_owner(user_id,team_id)
        if participant_id == user_id: raise RegistrationValidation("Team owner is already a member")
        participant=self.participants.get_by_id(participant_id)
        if participant is None or not participant.is_active: raise RegistrationValidation("Participant not found")
        if self._active_membership(participant_id): raise RegistrationConflict("Participant already belongs to an active team")
        mid=f"{team_id}:{participant_id}"; ref=self._ref(Collection.TEAM_MEMBERS,mid); claim=self._membership_claim(participant_id); t=now()
        def work(tx):
            snapshot = next(tx.get(ref), None)
            claim_snapshot = next(tx.get(claim), None)
            if claim_snapshot is not None and claim_snapshot.exists: raise RegistrationConflict("Participant already belongs to an active team")
            tx.create(claim,{"participant_user_id":participant_id,"team_id":team_id,"created_at":t})
            if snapshot is not None and snapshot.exists:
                stored=snapshot.to_dict() or {}
                if stored.get("active",True): raise RegistrationConflict("Participant is already a team member")
                tx.update(ref,{"active":True,"added_by_user_id":user_id,"updated_at":t,"version":int(stored.get("version",1))+1})
            else:
                tx.create(ref,TeamMemberDocument(id=mid,team_id=team_id,participant_user_id=participant_id,added_by_user_id=user_id,created_at=t,updated_at=t).to_firestore())
        run_transaction(self.client,work)
    def remove_member(self,user_id,team_id,participant_id):
        self.team_owner(user_id,team_id)
        if participant_id==user_id: raise RegistrationValidation("Team owner cannot be removed")
        ref=self._ref(Collection.TEAM_MEMBERS,f"{team_id}:{participant_id}")
        timestamp=now()
        def work(tx):
            snapshot=next(tx.get(ref),None)
            if snapshot is None or not snapshot.exists: raise RegistrationNotFound()
            stored=snapshot.to_dict() or {}
            if not stored.get("active",True): raise RegistrationNotFound()
            tx.update(ref,{"active":False,"updated_at":timestamp,"version":int(stored.get("version",1))+1})
            tx.delete(self._membership_claim(participant_id))
        run_transaction(self.client,work)

    def leave_team(self,user_id,team_id):
        team=self.team(user_id,team_id)
        if team.owner_user_id==user_id: raise RegistrationValidation("Team leader cannot leave the team. Deactivate the team instead.")
        ref=self._ref(Collection.TEAM_MEMBERS,f"{team_id}:{user_id}")
        timestamp=now()
        def work(tx):
            snapshot=next(tx.get(ref),None)
            if snapshot is None or not snapshot.exists or not (snapshot.to_dict() or {}).get("active",True): raise RegistrationNotFound()
            stored=snapshot.to_dict() or {}
            tx.update(ref,{"active":False,"updated_at":timestamp,"version":int(stored.get("version",1))+1})
            tx.delete(self._membership_claim(user_id))
        run_transaction(self.client,work)

    def search_participants(self, requester_id, query, team_id=None):
        term=" ".join(query.strip().casefold().split())
        if len(term)<2: return ()
        matches=[]
        for participant in self.participants.bounded_list(limit=100).items:
            if not participant.is_active or participant.user_id == requester_id: continue
            user=self.users.get_by_id(participant.user_id)
            if user is None or not user.is_active: continue
            values=(user.full_name,user.email,participant.contact_phone or "",participant.college or "",participant.department or "",participant.course or "",participant.student_id or "")
            if any(term in value.casefold() for value in values):
                memberships=self._active_membership(user.id)
                in_team=team_id is not None and any(member.team_id==team_id for member in memberships)
                invite_state="ALREADY_MEMBER" if in_team else "ANOTHER_ACTIVE_TEAM" if memberships else "AVAILABLE"
                matches.append({"participant_id":user.id,"full_name":user.full_name,"email":user.email,"college":participant.college,"department":participant.department,"course":participant.course,"student_id":participant.student_id,"contact_phone":participant.contact_phone,"invite_state":invite_state,"can_invite":invite_state=="AVAILABLE"})
            if len(matches)>=25: break
        return tuple(matches)

    def create_invitation(self, inviter_id, team_id, invitee_id):
        self.team_owner(inviter_id,team_id)
        if invitee_id == inviter_id: raise RegistrationValidation("Team owner is already a member")
        participant=self.participants.get_by_id(invitee_id)
        if participant is None or not participant.is_active: raise RegistrationValidation("Participant not found")
        if self._member_is_active(team_id,invitee_id): raise RegistrationConflict("Participant is already a team member")
        if self._active_membership(invitee_id): raise RegistrationConflict("Participant already belongs to an active team")
        pending=tuple(invitation for invitation in self.invitations.bounded_filtered_list(filters=(("invitee_user_id",invitee_id),),limit=100).items if invitation.team_id == team_id and invitation.status == TeamInvitationStatus.PENDING)
        if pending: raise RegistrationConflict("An invitation is already pending")
        timestamp=now(); invitation=TeamInvitationDocument(id=uuid4().hex,team_id=team_id,inviter_user_id=inviter_id,invitee_user_id=invitee_id,created_at=timestamp,updated_at=timestamp)
        invitation_ref=self._ref(Collection.TEAM_INVITATIONS,invitation.id); claim_ref=self._invitation_claim(team_id,invitee_id)
        def work(tx):
            claim_snapshot=next(tx.get(claim_ref),None)
            if claim_snapshot is not None and claim_snapshot.exists: raise RegistrationConflict("An invitation is already pending")
            tx.create(claim_ref,{"namespace":"team-invitation","team_id":team_id,"invitee_user_id":invitee_id,"created_at":timestamp})
            tx.create(invitation_ref,invitation.to_firestore())
        run_transaction(self.client,work)
        return invitation

    def list_invitations(self,user_id):
        return tuple(invitation for invitation in self.invitations.bounded_filtered_list(filters=(("invitee_user_id",user_id),),limit=100).items if invitation.status == TeamInvitationStatus.PENDING)

    def invitation(self,user_id,invitation_id):
        invitation=self.invitations.get_by_id(invitation_id)
        if invitation is None or invitation.invitee_user_id!=user_id: raise RegistrationNotFound()
        return invitation

    def accept_invitation(self,user_id,invitation_id):
        invitation=self.invitation(user_id,invitation_id)
        team=self.teams.get_by_id(invitation.team_id)
        if team is None or not team.active: raise RegistrationValidation("Team is not active")
        if self._active_membership(user_id): raise RegistrationConflict("Participant already belongs to an active team")
        member_ref=self._ref(Collection.TEAM_MEMBERS,f"{team.id}:{user_id}")
        invitation_ref=self._ref(Collection.TEAM_INVITATIONS,invitation.id)
        claim_ref=self._membership_claim(user_id); timestamp=now()
        def work(tx):
            invite_snapshot=next(tx.get(invitation_ref),None)
            claim_snapshot=next(tx.get(claim_ref),None)
            member_snapshot=next(tx.get(member_ref),None)
            if invite_snapshot is None or not invite_snapshot.exists or invite_snapshot.to_dict().get("status") != TeamInvitationStatus.PENDING.value: raise RegistrationConflict("Invitation is no longer pending")
            if claim_snapshot is not None and claim_snapshot.exists: raise RegistrationConflict("Participant already belongs to an active team")
            tx.create(claim_ref,{"participant_user_id":user_id,"team_id":team.id,"created_at":timestamp})
            if member_snapshot is not None and member_snapshot.exists:
                stored=member_snapshot.to_dict() or {}
                if stored.get("active",True): raise RegistrationConflict("Participant is already a team member")
                tx.update(member_ref,{"active":True,"added_by_user_id":invitation.inviter_user_id,"updated_at":timestamp,"version":int(stored.get("version",1))+1})
            else:
                tx.create(member_ref,TeamMemberDocument(id=member_ref.id,team_id=team.id,participant_user_id=user_id,added_by_user_id=invitation.inviter_user_id,created_at=timestamp,updated_at=timestamp).to_firestore())
            tx.update(invitation_ref,{"status":TeamInvitationStatus.ACCEPTED.value,"updated_at":timestamp,"version":invitation.version+1})
            tx.delete(self._invitation_claim(team.id,user_id))
        run_transaction(self.client,work)
        return self.invitations.get_by_id(invitation.id)

    def reject_invitation(self,user_id,invitation_id):
        invitation=self.invitation(user_id,invitation_id)
        if invitation.status != TeamInvitationStatus.PENDING: raise RegistrationConflict("Invitation is no longer pending")
        timestamp=now(); invitation_ref=self._ref(Collection.TEAM_INVITATIONS,invitation.id); claim_ref=self._invitation_claim(invitation.team_id,user_id)
        def work(tx):
            snapshot=next(tx.get(invitation_ref),None)
            if snapshot is None or not snapshot.exists or (snapshot.to_dict() or {}).get("status") != TeamInvitationStatus.PENDING.value: raise RegistrationConflict("Invitation is no longer pending")
            tx.update(invitation_ref,{"status":TeamInvitationStatus.REJECTED.value,"updated_at":timestamp,"version":invitation.version+1})
            tx.delete(claim_ref)
        run_transaction(self.client,work)
        return self.invitations.get_by_id(invitation.id)
    @staticmethod
    def _transaction_data(tx, ref):
        snapshot = next(tx.get(ref), None)
        return snapshot.to_dict() if snapshot is not None and snapshot.exists else None

    def transaction_participant(self, tx, participant_id, pending_users=None):
        if pending_users and participant_id in pending_users:
            return pending_users[participant_id].full_name
        from app.models.document import validate_document_id
        try:
            validate_document_id(participant_id)
        except ValueError:
            raise RegistrationValidation("Invalid participant") from None
        user = self._transaction_data(tx, self._ref(Collection.USERS, participant_id))
        profile = self._transaction_data(tx, self._ref(Collection.PARTICIPANTS, participant_id))
        if not user or not profile or profile.get("user_id") != participant_id or user.get("role") != UserRole.PARTICIPANT.value or not user.get("is_active") or not profile.get("is_active"):
            raise RegistrationValidation("Participant is not active or eligible")
        return user["full_name"]

    def validate_new_team(self, tx, team, member_ids, pending_users):
        if len(member_ids) != len(set(member_ids)):
            raise RegistrationConflict("Duplicate team member")
        if team.owner_user_id not in member_ids:
            raise RegistrationValidation("The team leader must be a member")
        for member_id in member_ids:
            name = self.transaction_participant(tx, member_id, pending_users)
            claim = self._transaction_data(tx, self._membership_claim(member_id))
            memberships = tx.get(self.client.collection(Collection.TEAM_MEMBERS.value).where("participant_user_id", "==", member_id))
            if claim or any(member.to_dict().get("active", True) for member in memberships):
                raise RegistrationConflict(f"{name} is already an active member of another team.")

    def write_new_team(self, tx, team, member_ids, actor_user_id):
        tx.create(self._ref(Collection.TEAMS, team.id), team.to_firestore())
        for member_id in member_ids:
            member = TeamMemberDocument(
                id=f"{team.id}:{member_id}", team_id=team.id, participant_user_id=member_id,
                added_by_user_id=actor_user_id, created_at=team.created_at, updated_at=team.updated_at,
            )
            tx.create(self._ref(Collection.TEAM_MEMBERS, member.id), member.to_firestore())
            tx.create(self._membership_claim(member_id), {
                "participant_user_id": member_id, "team_id": team.id, "created_at": team.created_at,
            })

    def prepare_registration(self, tx, user_id, selected, source="ONLINE", *, pending_team=None, pending_users=None):
        """Read/validate a complete registration before any writes, including current fees."""
        from app.models.document import validate_document_id
        if not selected:
            raise RegistrationValidation("Select at least one event")
        if source not in {"ONLINE", "ON_SPOT"}:
            raise RegistrationValidation("Unsupported registration source")
        if len({item.event_code.strip().upper() for item in selected}) != len(selected):
            raise RegistrationConflict("Duplicate event selection")
        resolved = []
        for selection in selected:
            matches = list(tx.get(self.client.collection(Collection.EVENTS.value).where("code", "==", selection.event_code.strip().upper()).limit(2)))
            if len(matches) != 1:
                raise RegistrationValidation("Event is not available for registration")
            event = EventDocument.from_firestore(matches[0].id, matches[0].to_dict())
            if not event.is_active or not event.is_published or not event.registration_open or event.status != EventStatus.OPEN:
                raise RegistrationValidation("Event is not available for registration")
            if event.capability.value != selection.participation_type.value:
                raise RegistrationValidation("Event participation type is invalid")
            team_id = None
            if event.capability == EventCapability.INDIVIDUAL:
                if selection.team_id is not None or selection.roster_participant_ids is not None:
                    raise RegistrationValidation("Individual event cannot use a team")
                roster = [user_id]
            else:
                if not selection.team_id:
                    raise RegistrationValidation("Team event requires a team")
                try:
                    validate_document_id(selection.team_id)
                except ValueError:
                    raise RegistrationNotFound("Team not found") from None
                team_id = selection.team_id
                if pending_team and pending_team[0].id == team_id:
                    team, active_ids = pending_team
                else:
                    team_data = self._transaction_data(tx, self._ref(Collection.TEAMS, team_id))
                    if not team_data:
                        raise RegistrationNotFound("Team not found")
                    team = TeamDocument.from_firestore(team_id, team_data)
                    active_ids = [member.to_dict()["participant_user_id"] for member in tx.get(
                        self.client.collection(Collection.TEAM_MEMBERS.value).where("team_id", "==", team_id)
                    ) if member.to_dict().get("active", True)]
                if not team.active or team.owner_user_id != user_id or user_id not in active_ids:
                    raise RegistrationValidation("Only the team leader may register and pay for the event roster")
                roster = list(active_ids if selection.roster_participant_ids is None else selection.roster_participant_ids)
                if len(roster) != len(set(roster)):
                    raise RegistrationConflict("Duplicate team member in event roster")
                if user_id not in roster or not set(roster).issubset(active_ids):
                    raise RegistrationValidation("The team roster is invalid; include the leader and active team members")
                if len(roster) < event.min_team_size:
                    raise RegistrationValidation(f"This event requires at least {event.min_team_size} members.")
                if len(roster) > event.max_team_size:
                    raise RegistrationValidation(f"This event allows a maximum of {event.max_team_size} members.")
            existing = [part.to_dict() for part in tx.get(self.client.collection(Collection.EVENT_PARTICIPATIONS.value).where("event_id", "==", event.id)) if part.to_dict().get("status") == "ACTIVE"]
            occupied = sum(len(part.get("roster_snapshot", [])) for part in existing)
            if event.capacity is not None and occupied + len(roster) > event.capacity:
                raise RegistrationConflict("Event capacity has been reached")
            for member_id in roster:
                name = self.transaction_participant(tx, member_id, pending_users)
                claim = self._transaction_data(tx, self._claim(f"{member_id}:{event.id}"))
                if claim or any(member_id in part.get("roster_snapshot", []) for part in existing):
                    raise RegistrationConflict(f"{name} is already registered for this event.")
            resolved.append((event, selection.participation_type, team_id, roster))
        timestamp = now()
        reg_id, payment_id = uuid4().hex, uuid4().hex
        registration = RegistrationDocument(
            id=reg_id, registration_number=f"OBS-{timestamp:%Y%m%d}-{uuid4().hex[:8].upper()}",
            participant_user_id=user_id, source=source, payment_obligation_id=payment_id,
            created_at=timestamp, updated_at=timestamp,
        )
        payment = PaymentObligationDocument(
            id=payment_id, registration_id=reg_id, participant_user_id=user_id,
            amount_paise=sum(event.fee_paise * len(roster) for event, _, _, roster in resolved),
            created_at=timestamp, updated_at=timestamp,
        )
        parts = [EventParticipationDocument(
            id=uuid4().hex, registration_id=reg_id, participant_user_id=user_id,
            event_id=event.id, participation_type=kind, team_id=team_id, roster_snapshot=roster,
            created_at=timestamp, updated_at=timestamp,
        ) for event, kind, team_id, roster in resolved]
        return registration, payment, parts

    def write_registration(self, tx, registration, payment, parts):
        tx.create(self._ref(Collection.REGISTRATIONS, registration.id), registration.to_firestore())
        tx.create(self._ref(Collection.PAYMENT_OBLIGATIONS, payment.id), payment.to_firestore())
        for part in parts:
            for member_id in part.roster_snapshot:
                tx.create(self._claim(f"{member_id}:{part.event_id}"), {
                    "participant_user_id": member_id, "event_id": part.event_id,
                    "registration_id": registration.id, "created_at": registration.created_at,
                })
            # Serialize capacity changes with concurrent registrations/event edits.
            tx.update(self._ref(Collection.EVENTS, part.event_id), {"updated_at": registration.created_at})
            tx.create(self._ref(Collection.EVENT_PARTICIPATIONS, part.id), part.to_firestore())

    def create_registration(self, user_id, selected, source="ONLINE", quote=False):
        def work(tx):
            registration, payment, parts = self.prepare_registration(tx, user_id, selected, source)
            if quote:
                return {"amount_paise": payment.amount_paise}
            self.write_registration(tx, registration, payment, parts)
            return registration
        return run_transaction(self.client, work)
    def _detail(self,user_id,reg):
        payment=self.payments.get_by_id(reg.payment_obligation_id); page=self.parts.bounded_filtered_list(filters=(("registration_id",reg.id),),limit=100)
        return reg,payment,page.items
    def response_data(self, user_id, reg, payment, parts):
        participant = self.participants.get_by_id(user_id)
        user = self.users.get_by_id(user_id)
        participation_rows = []
        for part in parts:
            event = self.events.get_by_id(part.event_id)
            team = self.teams.get_by_id(part.team_id) if part.team_id else None
            roster_names = [self._user_summary(member_id)["full_name"] for member_id in part.roster_snapshot]
            participation_rows.append({
                "id": part.id,
                "event_id": part.event_id,
                "event_code": event.code if event else None,
                "event_name": event.name if event else None,
                "participation_type": part.participation_type,
                "team_id": part.team_id,
                "team_name": team.name if team else None,
                "roster_snapshot": part.roster_snapshot,
                "roster_names": roster_names,
                "roster_count": len(part.roster_snapshot),
                "status": part.status.value,
            })
        return {
            "id": reg.id,
            "registration_number": reg.registration_number,
            "participant_user_id": reg.participant_user_id,
            "status": RegistrationStatus.PENDING_PAYMENT if reg.status == RegistrationStatus.DRAFT else reg.status,
            "payment": {"id": payment.id, "amount_paise": payment.amount_paise, "amount_paid_paise": payment.amount_paid_paise, "status": payment.status},
            "payments_enabled": self.payments_enabled,
            "participations": participation_rows,
            "participant_name": user.full_name if user else None,
            "participant_email": user.email if user else None,
            "college": participant.college if participant else None,
            "department": participant.department if participant else None,
            "course": participant.course if participant else None,
            "student_id": participant.student_id if participant else None,
            "year_of_study": participant.year_of_study if participant else None,
            "semester": participant.semester if participant else None,
            "created_at": reg.created_at,
            "updated_at": reg.updated_at,
            "version": reg.version,
        }
    def list_registrations(self,user_id): return tuple(r for r in self.registrations.bounded_list(limit=100).items if r.participant_user_id==user_id)
    def get_registration(self,user_id,reg_id):
        r=self.registrations.get_by_id(reg_id)
        if r is None or r.participant_user_id!=user_id: raise RegistrationNotFound()
        return self._detail(user_id,r)
