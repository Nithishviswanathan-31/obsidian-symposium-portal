import { apiRequest } from "@/lib/api";

export type Team = {
  id: string;
  name: string;
  owner_user_id: string;
  active: boolean;
  members: { participant_id: string; active: boolean }[];
};

export type Registration = {
  id: string;
  registration_number: string;
  status: string;
  payment: { id: string; amount_paise: number; status: string };
  participations: { id: string; event_id: string; participation_type: string; team_id: string | null; roster_snapshot: string[]; status: string }[];
};

const req = apiRequest;

export const listMyTeams = () => req<Team[]>("/api/v1/me/teams");
export const createTeam = (name: string) => req<Team>("/api/v1/me/teams", { method: "POST", body: JSON.stringify({ name }) });
export const addMember = (teamId: string, participantId: string) => req<void>(`/api/v1/me/teams/${teamId}/members`, { method: "POST", body: JSON.stringify({ participant_id: participantId }) });
export const createRegistration = (selected_events: { event_code: string; participation_type: "INDIVIDUAL" | "TEAM"; team_id?: string }[]) => req<Registration>("/api/v1/me/registrations", { method: "POST", body: JSON.stringify({ selected_events }) });
export const listRegistrations = () => req<Registration[]>("/api/v1/me/registrations");
export const getRegistration = (id: string) => req<Registration>(`/api/v1/me/registrations/${id}`);
export const createPaymentOrder = (id: string) => req<{ id: string; provider: string; provider_order_id: string; amount_paise: number; status: string }>(`/api/v1/me/registrations/${id}/payment-order`, { method: "POST" });

