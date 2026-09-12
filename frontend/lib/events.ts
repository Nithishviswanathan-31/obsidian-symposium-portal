import { apiRequest } from "@/lib/api";
export type EventItem = { id:string; code:string; name:string; short_label:string; category_id:string; capability:"INDIVIDUAL"|"TEAM"; min_team_size:number|null; max_team_size:number|null; fee_paise:number; capacity:number|null; waitlist_enabled:boolean; registration_open:boolean; is_active:boolean; is_published:boolean; status:"DRAFT"|"OPEN"|"CLOSED"|"INACTIVE"; description:string|null; eligibility:string|null; environment:string|null; duration:string|null; submission_deadline:string|null; mechanics:string|null; rules:string|null; restrictions:string|null; judging:string|null; created_at:string; updated_at:string; version:number };
export const listEvents=()=>apiRequest<EventItem[]>("/api/v1/public/events");
export const getEvent=(code:string)=>apiRequest<EventItem>(`/api/v1/public/events/${encodeURIComponent(code)}`);
export const adminEvents=()=>apiRequest<EventItem[]>("/api/v1/admin/events");
export const adminCategories=()=>apiRequest<{id:string;name:string;description:string|null}[]>("/api/v1/admin/event-categories");
export const adminEvent=(id:string)=>apiRequest<EventItem>(`/api/v1/admin/events/${encodeURIComponent(id)}`);
export const createAdminEvent=(payload:EventInputPayload)=>apiRequest<EventItem>("/api/v1/admin/events",{method:"POST",body:JSON.stringify(payload)});
export const updateAdminEvent=(id:string,payload:Partial<EventInputPayload>)=>apiRequest<EventItem>(`/api/v1/admin/events/${encodeURIComponent(id)}`,{method:"PATCH",body:JSON.stringify(payload)});

export type EventInputPayload = Omit<EventItem, "id"|"created_at"|"updated_at"|"version">;

export function eventFormPayload(form: HTMLFormElement): EventInputPayload {
  const data = new FormData(form);
  const numberOrNull = (name: string) => {
    const value = String(data.get(name) ?? "").trim();
    return value ? Number(value) : null;
  };
  const textOrNull = (name: string) => {
    const value = String(data.get(name) ?? "").trim();
    return value || null;
  };
  const capability = String(data.get("capability") ?? "INDIVIDUAL") as EventItem["capability"];
  return {
    code: String(data.get("code") ?? "").trim(), name: String(data.get("name") ?? "").trim(),
    short_label: String(data.get("short_label") ?? "").trim(), category_id: String(data.get("category_id") ?? "").trim(), capability,
    min_team_size: numberOrNull("min_team_size"), max_team_size: numberOrNull("max_team_size"),
    fee_paise: Number(data.get("fee_paise")), capacity: numberOrNull("capacity"), waitlist_enabled: data.get("waitlist_enabled") === "on",
    registration_open: data.get("registration_open") === "on", is_active: data.get("is_active") === "on", is_published: data.get("is_published") === "on",
    status: String(data.get("status") ?? "DRAFT") as EventItem["status"], description: textOrNull("description"), eligibility: textOrNull("eligibility"), environment: textOrNull("environment"), duration: textOrNull("duration"), submission_deadline: textOrNull("submission_deadline"),
    mechanics: textOrNull("mechanics"), rules: textOrNull("rules"), restrictions: textOrNull("restrictions"), judging: textOrNull("judging"),
  };
}

export function eventPatchPayload(form: HTMLFormElement, current: EventItem): Partial<EventInputPayload> {
  const payload = eventFormPayload(form);
  return Object.fromEntries(Object.entries(payload).filter(([key, value]) => current[key as keyof EventInputPayload] !== value));
}
