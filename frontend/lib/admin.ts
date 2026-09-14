import { apiRequest, apiUrl } from "@/lib/api";

export type AdminRow = Record<string, unknown>;
export type AttendanceRecord = { id: string; participant_id: string; event_id: string; event_code: string | null; event_name: string | null; team_name: string | null; checked_in: boolean; checked_out: boolean };
export type Venue = { id: string; name: string; normalized_name: string; description: string | null; capacity: number | null; is_active: boolean; created_at?: string; updated_at?: string; version?: number };
export type Schedule = { id: string; event_id: string; venue_id: string; venue_name?: string | null; event_date: string; start_time: string; end_time: string; room_or_hall: string; lunch_interval: string | null; snack_interval: string | null; is_published: boolean; created_at?: string; updated_at?: string; version?: number };

export const adminDashboard = () => apiRequest<Record<string, number>>("/api/v1/admin/dashboard");
export const adminRows = (kind: string) => apiRequest<AdminRow[]>(`/api/v1/admin/${kind}`);
export const adminPaymentStatus = () => apiRequest<{ payments_enabled: boolean }>("/api/v1/admin/payments/status");
export const adminAttendance = () => apiRequest<AttendanceRecord[]>("/api/v1/admin/attendance");
export const updateAttendance = (action: "check-in" | "check-out", eventParticipationId: string) =>
  apiRequest<AttendanceRecord>(`/api/v1/admin/attendance/${action}`, { method: "POST", body: JSON.stringify({ event_participation_id: eventParticipationId }) });
export const auditLogs = () => apiRequest<{ action: string; entity_type: string; entity_id: string }[]>("/api/v1/admin/audit-logs");
export const publishCertificate = (id: string) => apiRequest(`/api/v1/admin/certificates/${encodeURIComponent(id)}/publish`, { method: "POST" });
export const sendAnnouncement = (title: string, message: string) => apiRequest("/api/v1/admin/announcements", { method: "POST", body: JSON.stringify({ title, message, is_published: false }) });
export const sendNotification = (title: string, message: string, recipientUserIds: string[]) => apiRequest("/api/v1/admin/notifications", { method: "POST", body: JSON.stringify({ notification_type: "ADMIN", title, message, recipient_user_ids: recipientUserIds }) });
export const adminResultAction = (eventId: string, action: "aggregate" | "finalize" | "publish") => apiRequest(`/api/v1/admin/results/${encodeURIComponent(eventId)}/${action}`, { method: "POST" });
export const adminSchedules = () => apiRequest<Schedule[]>("/api/v1/admin/schedules");
export const adminVenues = () => apiRequest<Venue[]>("/api/v1/admin/venues");
export const createVenue = (payload: { name: string; description: string | null; capacity: number | null; is_active: boolean }) => apiRequest<Venue>("/api/v1/admin/venues", { method: "POST", body: JSON.stringify(payload) });
export const updateVenue = (id: string, payload: { name: string; description: string | null; capacity: number | null; is_active: boolean }) => apiRequest<Venue>(`/api/v1/admin/venues/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(payload) });
export const createSchedule = (payload: { event_id: string; venue_id: string; event_date: string; start_time: string; end_time: string; room_or_hall: string; lunch_interval: string | null; snack_interval: string | null; is_published: boolean }) => apiRequest<Schedule>("/api/v1/admin/schedules", { method: "POST", body: JSON.stringify(payload) });
export const updateSchedule = (id: string, payload: { event_id: string; venue_id: string; event_date: string; start_time: string; end_time: string; room_or_hall: string; lunch_interval: string | null; snack_interval: string | null; is_published: boolean }) => apiRequest<Schedule>(`/api/v1/admin/schedules/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(payload) });
export const publicSchedules = () => apiRequest<Schedule[]>("/api/v1/public/schedule");
export const reportUrl = (kind: string, format: string) => apiUrl(`/api/v1/admin/reports/${encodeURIComponent(kind)}.${encodeURIComponent(format)}`);

export type OnSpotParticipant = {
  user_id: string;
  email: string;
  full_name: string;
  contact_phone: string | null;
  whatsapp_number: string | null;
  college: string | null;
  department: string | null;
  course: string | null;
  student_id: string | null;
  year_of_study: number | null;
  semester: number | null;
  is_active: boolean;
};

export type OnSpotTeam = {
  id: string;
  name: string;
  owner_user_id: string;
  active: boolean;
  members: { participant_id: string; active: boolean; display_name: string | null; email: string | null; college: string | null }[];
};

export type OnSpotRegistration = {
  registration: {
    id: string;
    registration_number: string;
    participant_user_id: string;
    status: string;
    payment: { id: string; amount_paise: number; status: string };
    participations: { id: string; event_id: string; participation_type: string; team_id: string | null; roster_snapshot: string[]; roster_names: string[]; event_name: string | null; team_name: string | null; status: string }[];
  };
  participant: OnSpotParticipant;
  receipt: { registration_number: string; participant_name: string; event_names: string[]; team_names: string[]; selected_member_count: number; amount_paise: number; payment_status: string; source: "ON_SPOT"; payment_method: "MANUAL" };
};

export const searchOnSpotParticipants = (query: string) =>
  apiRequest<OnSpotParticipant[]>(`/api/v1/admin/on-spot/participants?query=${encodeURIComponent(query)}`);
export const createOnSpotParticipant = (payload: { email: string; full_name: string; password: string; contact_phone: string; whatsapp_number: string; college: string; department: string; course: string; student_id: string; year_of_study: number | null; semester: number | null }) =>
  apiRequest<OnSpotParticipant>("/api/v1/admin/on-spot/participants", { method: "POST", body: JSON.stringify({ ...payload, contact_phone: payload.contact_phone || null, whatsapp_number: payload.whatsapp_number || null, college: payload.college || null, department: payload.department || null, course: payload.course || null, student_id: payload.student_id || null }) });
export const onSpotTeams = (participantId: string) =>
  apiRequest<OnSpotTeam[]>(`/api/v1/admin/on-spot/participants/${encodeURIComponent(participantId)}/teams`);
export type OnSpotParticipantInput = {
  email: string; full_name: string; password: string; contact_phone: string | null;
  whatsapp_number: string | null; college: string | null; department: string | null;
  course: string | null; student_id: string | null; year_of_study: number | null; semester: number | null;
};
export type OnSpotRegistrationInput = {
  participant_id?: string;
  selected_events: { event_code: string; participation_type: "INDIVIDUAL" | "TEAM"; team_id?: string | null; roster_participant_ids?: string[] }[];
  payment_method: "MANUAL";
  new_team?: {
    name: string; leader_key: string; roster_keys: string[];
    members: { key: string; participant_id?: string; new_participant?: OnSpotParticipantInput }[];
  };
  quoted_amount_paise?: number;
};
export const createOnSpotRegistration = (payload: OnSpotRegistrationInput) =>
  apiRequest<OnSpotRegistration>("/api/v1/admin/on-spot/registrations", { method: "POST", body: JSON.stringify(payload) });
export const quoteOnSpotRegistration = (payload: OnSpotRegistrationInput) =>
  apiRequest<{ amount_paise: number }>("/api/v1/admin/on-spot/registrations/quote", { method: "POST", body: JSON.stringify(payload) });
