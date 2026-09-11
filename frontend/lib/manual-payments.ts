import { apiRequest, apiUrl } from "@/lib/api";

export type PaymentSettings = { upi_id: string; payee_name: string; payment_mobile: string; instructions: string; qr_image: string; manual_payment_enabled: boolean };
export type PaymentEvent = { event_name: string; team_name: string; participation_type: string; roster_names: string; selected_member_count: number };
export type Receipt = { receipt_number: string; participant_name: string; college: string; registration_number: string; events: PaymentEvent[]; payment_method: string; utr: string | null; amount_paise: number; payment_date: string };
export type ManualPayment = { id: string; provider: string; amount_paise: number; status: string; utr: string | null; has_screenshot: boolean; submitted_at: string; verified_at: string | null; rejection_reason: string | null; receipt: Receipt | null };
export type ManualDetail = { settings: PaymentSettings; payment: ManualPayment | null };
export type ManualReview = ManualPayment & { participant_name: string; email: string; college: string; department: string; course: string; student_id: string; contact_phone: string; registration_number: string; registration_status: string; amount_due_paise: number; events: PaymentEvent[] };
export const getManualPayment = (id: string) => apiRequest<ManualDetail>(`/api/v1/me/registrations/${id}/manual-payment`);
export const submitManualPayment = (id: string, utr: string, screenshot: string | null) => apiRequest<ManualDetail>(`/api/v1/me/registrations/${id}/manual-payment`, { method: "POST", body: JSON.stringify({ utr: utr || null, screenshot }) });
export async function readPaymentImage(file: File): Promise<string> {
  if (!["image/png", "image/jpeg"].includes(file.type) || file.size > 700 * 1024) throw new Error("Choose a PNG or JPEG up to 700 KiB.");
  return new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(String(reader.result)); reader.onerror = () => reject(new Error("Unable to read image")); reader.readAsDataURL(file); });
}
export async function viewProof(id: string, admin = false) {
  const response = await fetch(apiUrl(`/api/v1/${admin ? "admin" : "me"}/manual-payments/${id}/proof`), { credentials: "include", cache: "no-store" });
  if (!response.ok) throw new Error("Screenshot unavailable or access denied.");
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a"); link.href = url; link.target = "_blank"; link.rel = "noopener noreferrer"; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}
