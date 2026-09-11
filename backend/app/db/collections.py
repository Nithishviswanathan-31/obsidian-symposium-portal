"""Central names. Declaring a collection does not create any Firestore documents."""

from enum import StrEnum, unique


@unique
class Collection(StrEnum):
    USERS = "users"
    PARTICIPANTS = "participants"
    COLLEGES = "colleges"
    EVENTS = "events"
    EVENT_CATEGORIES = "event_categories"
    TEAMS = "teams"
    TEAM_MEMBERS = "team_members"
    TEAM_INVITATIONS = "team_invitations"
    REGISTRATIONS = "registrations"
    EVENT_PARTICIPATIONS = "event_participations"
    PAYMENT_OBLIGATIONS = "payment_obligations"
    PAYMENT_ORDERS = "payment_orders"
    PAYMENT_SETTINGS = "payment_settings"
    PAYMENT_PROOFS = "payment_proofs"
    ATTENDANCE = "attendance"
    JUDGES = "judges"
    JUDGE_ASSIGNMENTS = "judge_assignments"
    EVALUATION_CRITERIA = "evaluation_criteria"
    SCORE_SUBMISSIONS = "score_submissions"
    EVENT_RESULTS = "event_results"
    RESULT_TIES = "result_ties"
    CERTIFICATES = "certificates"
    NOTIFICATIONS = "notifications"
    NOTIFICATION_RECIPIENTS = "notification_recipients"
    ANNOUNCEMENTS = "announcements"
    VENUES = "venues"
    SCHEDULES = "schedules"
    AUDIT_LOGS = "audit_logs"


@unique
class SupportingCollection(StrEnum):
    UNIQUE_CLAIMS = "unique_claims"
    REGISTRATION_CLAIMS = "registration_claims"
    AUTH_SESSIONS = "auth_sessions"
    PASSWORD_RESET_TOKENS = "password_reset_tokens"
    PAYMENT_WEBHOOK_EVENTS = "payment_webhook_events"
    TEAM_MEMBERSHIP_CLAIMS = "team_membership_claims"
