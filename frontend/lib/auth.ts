import { apiRequest } from "@/lib/api";

export type UserRole = "PARTICIPANT" | "JUDGE" | "ADMIN";

export type User = {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type ParticipantProfile = {
  user_id: string;
  email: string | null;
  full_name: string | null;
  college: string | null;
  department: string | null;
  course: string | null;
  student_id: string | null;
  year_of_study: number | null;
  semester: number | null;
  contact_phone: string | null;
  whatsapp_number: string | null;
  profile_notes: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

type AuthEnvelope = { user: User };
export function getMe(): Promise<AuthEnvelope> {
  return apiRequest<AuthEnvelope>("/api/v1/auth/me");
}

export function login(email: string, password: string): Promise<AuthEnvelope> {
  return apiRequest<AuthEnvelope>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function register(payload: {
  email: string;
  full_name: string;
  password: string;
  contact_phone: string;
  whatsapp_number: string | null;
  college: string;
  department: string;
  course: string;
  student_id: string;
  year_of_study: number;
  semester: number;
}): Promise<AuthEnvelope> {
  return apiRequest<AuthEnvelope>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export const getParticipantProfile = () => apiRequest<ParticipantProfile>("/api/v1/auth/participant");
export const updateParticipantProfile = (payload: Omit<ParticipantProfile, "user_id" | "email" | "profile_notes" | "is_active" | "created_at" | "updated_at">) =>
  apiRequest<ParticipantProfile>("/api/v1/auth/participant", { method: "PATCH", body: JSON.stringify(payload) });

export function logout(): Promise<{ message: string }> {
  return apiRequest<{ message: string }>("/api/v1/auth/logout", { method: "POST" });
}
