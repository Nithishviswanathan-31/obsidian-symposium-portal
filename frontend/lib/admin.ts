import { apiRequest, apiUrl } from "@/lib/api";

export type AdminRow = Record<string, unknown>;
export type AttendanceRecord = { id: string; participant_id: string; event_id: string; checked_in: boolean; checked_out: boolean };
export type Venue = { id: string; name: string; normalized_name: string; description: string | null; capacity: number | null; is_active: boolean; created_at?: string; updated_at?: string; version?: number };
export type Schedule = { id: string; event_id: string; venue_id: string; venue_name?: string | null; event_date: string; start_time: string; end_time: string; room_or_hall: string; lunch_interval: string | null; snack_interval: string | null; is_published: boolean; created_at?: string; updated_at?: string; version?: number };

export const adminDashboard = () => apiRequest<Record<string, number>>("/api/v1/admin/dashboard");
export const adminRows = (kind: string) => apiRequest<AdminRow[]>(`/api/v1/admin/${kind}`);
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
