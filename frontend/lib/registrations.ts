import { apiRequest } from "@/lib/api";

export type Team = {
  id: string;
  name: string;
  owner_user_id: string;
  owner_name: string | null;
  is_owner: boolean;
  active: boolean;
  members: { participant_id: string; active: boolean; display_name: string | null; email: string | null; college: string | null; department: string | null; course: string | null; student_id: string | null; is_current_user: boolean }[];
};

export type TeamParticipant = { participant_id: string; full_name: string; email: string; college: string | null; department: string | null; course: string | null; student_id: string | null; contact_phone: string | null; invite_state: "AVAILABLE" | "ALREADY_MEMBER" | "ANOTHER_ACTIVE_TEAM"; can_invite: boolean };
export type TeamInvitation = { id: string; team_id: string; team_name: string; inviter_user_id: string; inviter_name: string; invitee_user_id: string; status: "PENDING" | "ACCEPTED" | "REJECTED"; created_at: string; updated_at: string; version: number };

export type Registration = {
  id: string;
  registration_number: string;
  participant_name: string | null;
  participant_email: string | null;
  college: string | null;
  department: string | null;
  course: string | null;
  student_id: string | null;
  year_of_study: number | null;
  semester: number | null;
  status: string;
  payments_enabled: boolean;
  payment: { id: string; amount_paise: number; amount_paid_paise: number; status: string };
  participations: { id: string; event_id: string; event_code: string | null; event_name: string | null; participation_type: string; team_id: string | null; team_name: string | null; roster_snapshot: string[]; roster_names: string[]; roster_count: number; status: string }[];
};

const req = apiRequest;

export const listMyTeams = () => req<Team[]>("/api/v1/me/teams");
export const createTeam = (name: string) => req<Team>("/api/v1/me/teams", { method: "POST", body: JSON.stringify({ name }) });
export const updateTeam = (teamId: string, name: string) => req<Team>(`/api/v1/me/teams/${teamId}`, { method: "PATCH", body: JSON.stringify({ name }) });
export const deactivateTeam = (teamId: string) => req<Team>(`/api/v1/me/teams/${teamId}`, { method: "DELETE" });
export const leaveTeam = (teamId: string) => req<void>(`/api/v1/me/teams/${teamId}/leave`, { method: "DELETE" });
export const addMember = (teamId: string, participantId: string) => req<void>(`/api/v1/me/teams/${teamId}/members`, { method: "POST", body: JSON.stringify({ participant_id: participantId }) });
export const removeTeamMember = (teamId: string, participantId: string) => req<void>(`/api/v1/me/teams/${teamId}/members/${participantId}`, { method: "DELETE" });
export const searchTeamParticipants = (query: string, teamId?: string) => req<TeamParticipant[]>(`/api/v1/me/team-participants?query=${encodeURIComponent(query)}${teamId ? `&team_id=${encodeURIComponent(teamId)}` : ""}`);
export const sendTeamInvitation = (teamId: string, inviteeUserId: string) => req<TeamInvitation>(`/api/v1/teams/${teamId}/invitations`, { method: "POST", body: JSON.stringify({ invitee_user_id: inviteeUserId }) });
export const listTeamInvitations = () => req<TeamInvitation[]>("/api/v1/team-invitations");
export const acceptTeamInvitation = (invitationId: string) => req<TeamInvitation>(`/api/v1/team-invitations/${invitationId}/accept`, { method: "POST" });
export const rejectTeamInvitation = (invitationId: string) => req<TeamInvitation>(`/api/v1/team-invitations/${invitationId}/reject`, { method: "POST" });
export type RegistrationSelection = { event_code: string; participation_type: "INDIVIDUAL" | "TEAM"; team_id?: string; roster_participant_ids?: string[] };
export const createRegistration = (selected_events: RegistrationSelection[]) => req<Registration>("/api/v1/me/registrations", { method: "POST", body: JSON.stringify({ selected_events }) });
export const quoteRegistration = (selected_events: RegistrationSelection[]) => req<{ amount_paise: number }>("/api/v1/me/registrations/quote", { method: "POST", body: JSON.stringify({ selected_events }) });
export function registrationStatus(item: Registration): string {
  if (item.payment.status === "PAID") return "CONFIRMED · PAID";
  if (item.payment.status === "PENDING_VERIFICATION") return "PAYMENT VERIFICATION PENDING";
  if (item.payment.status === "REJECTED") return "PAYMENT REJECTED";
  return item.payment.status === "PENDING" ? "PAYMENT PENDING" : item.payment.status.replaceAll("_", " ");
}
export const listRegistrations = () => req<Registration[]>("/api/v1/me/registrations");
export const getRegistration = (id: string) => req<Registration>(`/api/v1/me/registrations/${id}`);
export type PaymentOrder = { id: string; obligation_id: string; provider: string; provider_order_id: string; payment_session_id: string | null; amount_paise: number; currency: string; status: string };
export const createPaymentOrder = (id: string) => req<PaymentOrder>(`/api/v1/me/registrations/${id}/payment-order`, { method: "POST" });
export const verifyPayment = (id: string, paymentId?: string) => req<{ id: string; amount_paise: number; amount_paid_paise: number; status: string; currency: string }>(`/api/v1/me/registrations/${id}/payment/verify`, { method: "POST", body: JSON.stringify({ payment_id: paymentId ?? null, signature: null }) });
