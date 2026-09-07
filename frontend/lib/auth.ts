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

export function register(email: string, fullName: string, password: string): Promise<AuthEnvelope> {
  return apiRequest<AuthEnvelope>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, full_name: fullName, password }),
  });
}

export function logout(): Promise<{ message: string }> {
  return apiRequest<{ message: string }>("/api/v1/auth/logout", { method: "POST" });
}
