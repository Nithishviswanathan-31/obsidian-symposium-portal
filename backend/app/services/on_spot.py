"""Admin-owned event-day registration workflows backed by Firestore."""

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from google.cloud.firestore_v1 import Client

from app.db.collections import Collection
from app.models.auth import ParticipantDocument, UserRole
from app.schemas.admin import (
    OnSpotParticipantCreateInput,
    OnSpotParticipantResponse,
    OnSpotReceiptResponse,
    OnSpotRegistrationResponse,
)
from app.schemas.registration import (
    ParticipationResponse,
    PaymentSummary,
    RegistrationResponse,
)
from app.services.auth import AuthService, DuplicateEmailError
from app.services.payments import PaymentError, PaymentNotFound, PaymentService
from app.services.registrations import (
    RegistrationConflict,
    RegistrationService,
    RegistrationValidation,
)


class OnSpotNotFound(LookupError):
    pass


class OnSpotConflict(ValueError):
    pass


class OnSpotValidation(ValueError):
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
            college=participant.college,
            course=participant.course,
            year_of_study=participant.year_of_study,
            is_active=participant.is_active,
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
        return self.registrations.list_teams(participant_id)

    def create_registration(self, *, actor_user_id: str, participant_id: str, selected_events, payment_method: str) -> OnSpotRegistrationResponse:
        participant = self.participant_response(participant_id)
        if payment_method != "MANUAL":
            raise OnSpotValidation("Only manual payment is supported for on-spot registration")
        try:
            registration = self.registrations.create_registration(participant_id, selected_events, source="ON_SPOT")
        except RegistrationConflict as error:
            raise OnSpotConflict(str(error)) from error
        except RegistrationValidation as error:
            raise OnSpotValidation(str(error)) from error
        payment = self.registrations.payments.get_by_id(registration.payment_obligation_id)
        if payment is None:
            raise OnSpotValidation("Payment obligation could not be created")
        try:
            settled = self.payments.on_spot(registration.id, payment.amount_paise, actor_user_id=actor_user_id)
        except (PaymentError, PaymentNotFound) as error:
            raise OnSpotValidation(str(error)) from error
        if settled is None:
            raise OnSpotValidation("Payment settlement could not be verified")
        refreshed_registration = self.registrations.registrations.get_by_id(registration.id)
        if refreshed_registration is None:
            raise OnSpotValidation("Registration could not be reloaded after payment")
        registration, _, participations = self.registrations._detail(participant_id, refreshed_registration)
        event_names = []
        for participation in participations:
            event = self.registrations.events.get_by_id(participation.event_id)
            if event is not None:
                event_names.append(event.name)
        registration_response = RegistrationResponse(
            id=registration.id,
            registration_number=registration.registration_number,
            participant_user_id=registration.participant_user_id,
            status=registration.status,
            payment=PaymentSummary(id=settled.id, amount_paise=settled.amount_paise, status=settled.status),
            participations=[ParticipationResponse(id=item.id, event_id=item.event_id, participation_type=item.participation_type, team_id=item.team_id, roster_snapshot=item.roster_snapshot, status=item.status.value) for item in participations],
            created_at=registration.created_at,
            updated_at=registration.updated_at,
            version=registration.version,
        )
        self._audit(
            actor_user_id=actor_user_id,
            action="ON_SPOT_REGISTRATION_CREATE",
            entity_type="registration",
            entity_id=registration.id,
            metadata={"participant_user_id": participant_id, "amount_paise": settled.amount_paise, "payment_method": payment_method},
        )
        receipt = OnSpotReceiptResponse(
            registration_number=registration.registration_number,
            participant_name=participant.full_name,
            event_names=event_names,
            amount_paise=settled.amount_paise,
            payment_status=settled.status,
        )
        return OnSpotRegistrationResponse(registration=registration_response, participant=participant, receipt=receipt)
