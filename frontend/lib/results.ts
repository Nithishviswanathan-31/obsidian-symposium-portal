import { apiRequest, apiUrl } from "@/lib/api";

const req = apiRequest;

export const myResults = () => req<{ id: string; event_id: string; score: number; rank: number; status: string; team_id: string | null }[]>("/api/v1/me/results");
export const myCertificates = () => req<{ id: string; certificate_identifier: string; event_id: string; result_id: string | null; status: string; is_published: boolean }[]>("/api/v1/me/certificates");
export const createCertificate = (resultId: string, certificateType = "WINNER") =>
  req("/api/v1/me/certificates", { method: "POST", body: JSON.stringify({ result_id: resultId, certificate_type: certificateType }) });
export const downloadCertificate = (id: string) => apiUrl(`/api/v1/me/certificates/${id}/download`);
