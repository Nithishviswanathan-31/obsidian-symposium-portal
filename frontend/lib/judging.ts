import { apiRequest } from "@/lib/api";

type JudgeAccount = {
  id: string;
  email: string;
  full_name: string;
  role: "JUDGE";
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type JudgeProfile = {
  id: string;
  user_id: string;
  display_name: string;
  active: boolean;
  created_at: string;
  updated_at: string;
  version: number;
};

export type Assignment = {
  id: string;
  judge_id: string;
  event_id: string;
  event_code: string | null;
  event_name: string | null;
  is_active: boolean;
};

export type CriteriaItem = {
  id: string;
  maximum_score: number;
  weight: number;
};

export type Criteria = {
  id: string;
  event_id: string;
  criteria_version: number;
  title: string;
  items: CriteriaItem[];
};

export type CriteriaInput = {
  title: string;
  items: CriteriaItem[];
};

export type ScoreSubmission = {
  id: string;
  scores: Record<string, number>;
  total_score: number;
  status: "DRAFT" | "SUBMITTED" | "FINALIZED";
  notes: string | null;
};

export const createJudge = (payload: { full_name: string; email: string; password: string }) =>
  apiRequest<JudgeAccount>("/api/v1/admin/judging/judges", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const adminJudges = () => apiRequest<JudgeProfile[]>("/api/v1/admin/judging/judges");
export const adminAssignments = () => apiRequest<Assignment[]>("/api/v1/admin/judging/assignments");
export const createAssignment = (payload: { judge_id: string; event_id: string }) =>
  apiRequest<Assignment>("/api/v1/admin/judging/assignments", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const assignments = () => apiRequest<Assignment[]>("/api/v1/judge/assignments");
export const criteria = (id: string) => apiRequest<Criteria>(`/api/v1/judge/events/${id}/criteria`);

export const createCriteria = (eventId: string, payload: CriteriaInput) =>
  apiRequest<Criteria>(`/api/v1/admin/judging/events/${eventId}/criteria`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
export const participants = (id: string) => apiRequest<{ id: string; event_id: string; participant_id: string; participant_name: string | null; team_name: string | null }[]>(`/api/v1/judge/events/${id}/participants`);
export const getScore = (id: string) => apiRequest<ScoreSubmission | null>(`/api/v1/judge/score-submissions/${id}`);
export const saveScore = (id: string, scores: Record<string, number>, notes?: string) =>
  apiRequest<ScoreSubmission>(`/api/v1/judge/score-submissions/${id}`, { method: "PUT", body: JSON.stringify({ scores, notes }) });
export const submitScore = (id: string, scores: Record<string, number>, notes?: string) =>
  apiRequest<ScoreSubmission>(`/api/v1/judge/score-submissions/${id}/submit`, { method: "POST", body: JSON.stringify({ scores, notes }) });
