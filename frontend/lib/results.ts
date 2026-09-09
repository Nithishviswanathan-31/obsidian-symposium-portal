import { apiRequest, apiUrl } from "@/lib/api";

const req = apiRequest;

export type Result = { id: string; event_id: string; event_code: string | null; event_name: string | null; score: number; rank: number; status: string; team_id: string | null; team_name: string | null };
export type Certificate = { id: string; certificate_identifier: string; event_id: string; event_code: string | null; event_name: string | null; result_id: string | null; status: string; is_published: boolean };
export const myResults = () => req<Result[]>("/api/v1/me/results");
export const myCertificates = () => req<Certificate[]>("/api/v1/me/certificates");
export const createCertificate = (resultId: string, certificateType = "WINNER") =>
  req("/api/v1/me/certificates", { method: "POST", body: JSON.stringify({ result_id: resultId, certificate_type: certificateType }) });
export const downloadCertificate = (id: string) => apiUrl(`/api/v1/me/certificates/${id}/download`);
