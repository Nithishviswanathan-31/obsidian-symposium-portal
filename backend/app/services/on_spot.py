"""Admin-owned event-day registration workflows backed by Firestore."""

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from google.api_core.exceptions import GoogleAPICallError, RetryError
from google.cloud.firestore_v1 import Client

from app.db.collections import Collection
from app.models.auth import ParticipantDocument, UserRole
from app.models.registration import TeamDocument
from app.repositories.transactions import run_transaction
from app.schemas.admin import (
    OnSpotParticipantCreateInput,
    OnSpotParticipantResponse,
    OnSpotReceiptResponse,
    OnSpotRegistrationInput,
    OnSpotRegistrationResponse,
)
from app.schemas.registration import (
    RegistrationResponse,
)
from app.services.auth import AuthService, DuplicateEmailError, normalize_email
from app.services.payments import PaymentService
from app.services.registrations import (
    RegistrationConflict,
    RegistrationNotFound,
    RegistrationService,
    RegistrationValidation,
)


class OnSpotNotFound(LookupError):
    pass


class OnSpotConflict(ValueError):
    pass


class OnSpotValidation(ValueError):
    pass


class OnSpotUnavailable(RuntimeError):
    pass


class OnSpotService:
    def __init__(self, client: Client, auth: AuthService, registrations: RegistrationService, payments: PaymentService):
        self.client = client
        self.auth = auth
        self.registrations = registrations
        self.payments = payments

    @staticmethod
    def _now() -> datetime:
        return datetime.now(UTC)

    def _audit(self, *, actor_user_id: str, action: str, entity_type: str, entity_id: str, metadata: dict[str, Any]) -> None:
        self.client.collection(Collection.AUDIT_LOGS.value).document(uuid4().hex).create({
            "actor_user_id": actor_user_id,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "metadata": metadata,
            "created_at": self._now(),
        })

    def _user_snapshot(self, user_id: str):
        snapshot = self.client.collection(Collection.USERS.value).document(user_id).get()
        if not snapshot.exists:
            raise OnSpotNotFound("Participant not found")
        return snapshot

    def participant_response(self, user_id: str) -> OnSpotParticipantResponse:
        user_snapshot = self._user_snapshot(user_id)
        user = user_snapshot.to_dict() or {}
        if user.get("role") != UserRole.PARTICIPANT.value or not user.get("is_active", False):
            raise OnSpotNotFound("Participant not found")
        participant_snapshot = self.client.collection(Collection.PARTICIPANTS.value).document(user_id).get()
        if not participant_snapshot.exists:
            raise OnSpotNotFound("Participant not found")
        participant = ParticipantDocument.model_validate({**(participant_snapshot.to_dict() or {}), "id": user_id})
        return OnSpotParticipantResponse(
            user_id=user_id,
            email=str(user["email"]),
            full_name=str(user["full_name"]),
            contact_phone=participant.contact_phone,
            whatsapp_number=participant.whatsapp_number,
            department=participant.department,
            student_id=participant.student_id,
            college=participant.college,
            course=participant.course,
            year_of_study=participant.year_of_study,
            is_active=participant.is_active,
            semester=participant.semester,
        )

    def search_participants(self, query: str, limit: int = 20) -> list[OnSpotParticipantResponse]:
        term = query.strip().casefold()
        if len(term) < 2:
            return []
        registration_ids: set[str] = set()
        registration_query = self.client.collection(Collection.REGISTRATIONS.value).where(
            "registration_number", "==", query.strip().upper()
        ).limit(limit)
        for snapshot in registration_query.stream():
            data = snapshot.to_dict() or {}
            participant_id = data.get("participant_user_id")
            if isinstance(participant_id, str):
                registration_ids.add(participant_id)

        matches: list[OnSpotParticipantResponse] = []
        for snapshot in self.client.collection(Collection.USERS.value).order_by("__name__").limit(100).stream():
            data = snapshot.to_dict() or {}
            if data.get("role") != UserRole.PARTICIPANT.value or not data.get("is_active", False):
                continue
            participant_snapshot = self.client.collection(Collection.PARTICIPANTS.value).document(snapshot.id).get()
            if not participant_snapshot.exists:
                continue
            profile = participant_snapshot.to_dict() or {}
            searchable = (
                str(data.get("email", "")),
                str(data.get("full_name", "")),
                str(profile.get("contact_phone", "")),
            )
            if snapshot.id not in registration_ids and not any(term in value.casefold() for value in searchable):
                continue
            matches.append(self.participant_response(snapshot.id))
            if len(matches) >= limit:
                break
        return matches

    def create_participant(self, payload: OnSpotParticipantCreateInput, actor_user_id: str) -> OnSpotParticipantResponse:
        try:
            public_user, _ = self.auth.register(
            email=str(payload.email),
            full_name=payload.full_name,
            password=payload.password.get_secret_value(),
            contact_phone=payload.contact_phone, whatsapp_number=payload.whatsapp_number,
            college=payload.college, department=payload.department, course=payload.course,
            student_id=payload.student_id, year_of_study=payload.year_of_study, semester=payload.semester,
            )
        except DuplicateEmailError as error:
            raise OnSpotConflict("An account with this email already exists") from error
        user_id = str(public_user["id"])
        updates = {
            "contact_phone": payload.contact_phone,
            "whatsapp_number": payload.whatsapp_number,
            "college": payload.college,
            "department": payload.department,
            "course": payload.course,
            "student_id": payload.student_id,
            "year_of_study": payload.year_of_study,
            "semester": payload.semester,
            "updated_at": self._now(),
        }
        self.client.collection(Collection.PARTICIPANTS.value).document(user_id).update(updates)
        self._audit(
            actor_user_id=actor_user_id,
            action="ON_SPOT_PARTICIPANT_CREATE",
            entity_type="participant",
            entity_id=user_id,
            metadata={"email": str(payload.email)},
        )
        return self.participant_response(user_id)

    def participant_teams(self, participant_id: str):
        self.participant_response(participant_id)
        return tuple(team for team in self.registrations.list_teams(participant_id) if team.owner_user_id == participant_id)

    def submit(self, payload: OnSpotRegistrationInput, actor_user_id: str, *, quote=False):
        """Compose existing services; all domain writes share one native transaction."""
        accounts = []
        pending_team = None
        selected = payload.selected_events
        leader_id = payload.participant_id
        if payload.new_team:
            draft = payload.new_team
            identities = {}
            emails = set()
            existing_ids = set()
            for member in draft.members:
                if member.participant_id:
                    if member.participant_id in existing_ids:
                        raise OnSpotConflict("Duplicate team member")
                    existing_ids.add(member.participant_id)
                    identities[member.key] = member.participant_id
                else:
                    details = member.new_participant
                    email = normalize_email(str(details.email))
                    if email in emails:
                        raise OnSpotConflict("Duplicate participant email in team draft")
                    emails.add(email)
                    data = details.model_dump(exclude={"password"})
                    try:
                        account = self.auth.prepare_participant(**data, password=details.password.get_secret_value())
                    except ValueError:
                        raise OnSpotValidation("Participant fields or password do not meet the account requirements") from None
                    accounts.append(account)
                    identities[member.key] = account[0].id
            leader_id = identities[draft.leader_key]
            timestamp = self._now()
            team = TeamDocument(id=uuid4().hex, name=draft.name, owner_user_id=leader_id, created_at=timestamp, updated_at=timestamp)
            pending_team = (team, list(identities.values()))
            selected = [selected[0].model_copy(update={"team_id": team.id, "roster_participant_ids": [identities[key] for key in draft.roster_keys]})]
        pending_users = {user.id: user for user, _ in accounts}

        def audit(tx, action, entity_type, entity_id, metadata):
            tx.create(self.client.collection(Collection.AUDIT_LOGS.value).document(uuid4().hex), {
                "actor_user_id": actor_user_id, "action": action, "entity_type": entity_type,
                "entity_id": entity_id, "metadata": metadata, "created_at": self._now(),
            })

        def work(tx):
            # API also checks the session/role. Recheck actor state within the write boundary.
            actor = self.registrations._transaction_data(tx, self.client.collection(Collection.USERS.value).document(actor_user_id))
            if not actor or actor.get("role") != UserRole.ADMIN.value or not actor.get("is_active"):
                raise OnSpotValidation("An active admin account is required")
            for user, _ in accounts:
                self.auth.validate_prepared_participant(tx, user)
            if pending_team:
                self.registrations.validate_new_team(tx, *pending_team, pending_users)
            registration, payment, parts = self.registrations.prepare_registration(
                tx, leader_id, selected, "ON_SPOT", pending_team=pending_team, pending_users=pending_users,
            )
            if quote:
                return {"amount_paise": payment.amount_paise}
            if payload.quoted_amount_paise is not None and payload.quoted_amount_paise != payment.amount_paise:
                raise OnSpotConflict("The event fee has changed. Review the updated amount before confirming payment.")
            # No reads below this point. Never invoke account sessions or external payment providers.
            metadata = {
                "participant_user_id": leader_id, "source": "ON_SPOT", "payment_method": "MANUAL",
                "amount_paise": payment.amount_paise, "event_ids": [part.event_id for part in parts],
                "team_ids": [part.team_id for part in parts if part.team_id],
                "participant_ids": list(dict.fromkeys(member for part in parts for member in part.roster_snapshot)),
            }
            for user, profile in accounts:
                self.auth.write_prepared_participant(tx, user, profile)
                audit(tx, "ON_SPOT_PARTICIPANT_CREATE", "participant", user.id, {"registration_id": registration.id, "source": "ON_SPOT"})
            if pending_team:
                self.registrations.write_new_team(tx, *pending_team, actor_user_id)
                audit(tx, "ON_SPOT_TEAM_CREATE", "team", pending_team[0].id, {**metadata, "member_ids": pending_team[1]})
            registration, payment = self.payments.settle_new_on_spot(tx, registration, payment, actor_user_id)
            self.registrations.write_registration(tx, registration, payment, parts)
            audit(tx, "ON_SPOT_REGISTRATION_CREATE", "registration", registration.id, metadata)
            return registration, payment, parts

        try:
            result = run_transaction(self.client, work)
        except DuplicateEmailError:
            raise OnSpotConflict("An account with this email already exists. Add the existing participant instead.") from None
        except RegistrationNotFound:
            raise OnSpotNotFound("Team not found") from None
        except RegistrationConflict as error:
            raise OnSpotConflict(str(error)) from None
        except RegistrationValidation as error:
            raise OnSpotValidation(str(error)) from None
        except (GoogleAPICallError, RetryError):
            raise OnSpotUnavailable("Registration could not be completed. No partial registration is committed; check registration history before retrying.") from None
        except (OnSpotConflict, OnSpotValidation):
            raise
        except ValueError as error:
            # The Firestore SDK wraps exhausted transaction retries in ValueError.
            if isinstance(error.__cause__, GoogleAPICallError):
                raise OnSpotUnavailable("Registration is busy. Check registration history, then retry; no partial registration is committed.") from None
            raise OnSpotValidation("The team roster or participant data is invalid") from None
        if quote:
            return result
        registration, payment, parts = result
        try:
            return self._registration_response(leader_id, registration, payment, parts)
        except (GoogleAPICallError, RetryError, OnSpotNotFound):
            raise OnSpotUnavailable(
                f"Registration {registration.registration_number} was confirmed, but the receipt could not be loaded. Open registration history before retrying."
            ) from None

    def _registration_response(self, leader_id, registration, payment, parts):
        participant = self.participant_response(leader_id)
        response = RegistrationResponse.model_validate(self.registrations.response_data(leader_id, registration, payment, parts))
        receipt = OnSpotReceiptResponse(
            registration_number=registration.registration_number, participant_name=participant.full_name,
            event_names=[part.event_name or part.event_id for part in response.participations],
            team_names=list(dict.fromkeys(part.team_name for part in response.participations if part.team_name)),
            selected_member_count=sum(len(part.roster_snapshot) for part in parts),
            amount_paise=payment.amount_paise, payment_status=payment.status,
        )
        return OnSpotRegistrationResponse(registration=response, participant=participant, receipt=receipt)

    def create_registration(self, *, actor_user_id, participant_id, selected_events, payment_method):
        return self.submit(OnSpotRegistrationInput(
            participant_id=participant_id, selected_events=selected_events, payment_method=payment_method,
        ), actor_user_id)
