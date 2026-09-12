"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useParams, useRouter } from "next/navigation";

import { adminEvent, eventPatchPayload, updateAdminEvent, type EventItem } from "@/lib/events";

function checked(value: boolean) { return value ? { defaultChecked: true } : {}; }

export default function EditEventPage() {
  const { eventId } = useParams<{ eventId: string }>();
  const router = useRouter();
  const [item, setItem] = useState<EventItem | null>(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => { if (eventId) adminEvent(eventId).then(setItem).catch(() => setError("Event could not be loaded.")); }, [eventId]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setSaving(true);
    try { if (!item) return; await updateAdminEvent(eventId, eventPatchPayload(event.currentTarget, item)); router.push("/admin/events?updated=1"); router.refresh(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Event could not be saved."); }
    finally { setSaving(false); }
  }

  if (!item) return <main><p className="eyebrow">Admin / Events</p><h1>Edit event</h1>{error ? <p className="form-error" role="alert">{error}</p> : <p className="form-note">Loading event…</p>}</main>;

  return <main><p className="eyebrow">Admin / Events</p><h1>Edit event</h1><p className="form-note">Update the live event details used by the public View Event page. The standard fee is ₹150 per selected participant. Fee changes apply to new registrations.</p><form className="auth-form" onSubmit={submit}>
    <label>Code<input name="code" required defaultValue={item.code} /></label>
    <label>Name<input name="name" required defaultValue={item.name} /></label>
    <label>Short label<input name="short_label" required defaultValue={item.short_label} /></label>
    <label>Category ID<input name="category_id" required defaultValue={item.category_id} /></label>
    <label>Capability<select name="capability" defaultValue={item.capability}><option>INDIVIDUAL</option><option>TEAM</option></select></label>
    <label>Fee (paise)<input name="fee_paise" type="number" min="0" step="1" required defaultValue={item.fee_paise} /></label>
    <label>Description<textarea name="description" rows={4} defaultValue={item.description ?? ""} /></label>
    <label>Eligibility<textarea name="eligibility" rows={4} defaultValue={item.eligibility ?? ""} /></label>
    <label>Environment<textarea name="environment" rows={3} defaultValue={item.environment ?? ""} /></label>
    <label>Duration / time control<textarea name="duration" rows={3} defaultValue={item.duration ?? ""} /></label>
    <label>Submission deadline<textarea name="submission_deadline" rows={2} defaultValue={item.submission_deadline ?? ""} /></label>
    <label>Mechanics<textarea name="mechanics" rows={4} defaultValue={item.mechanics ?? ""} /></label>
    <label>Rules<textarea name="rules" rows={4} defaultValue={item.rules ?? ""} /></label>
    <label>Restrictions<textarea name="restrictions" rows={4} defaultValue={item.restrictions ?? ""} /></label>
    <label>Judging / evaluation criteria<textarea name="judging" rows={4} defaultValue={item.judging ?? ""} /></label>
    <label>Minimum team size<input name="min_team_size" type="number" min="1" defaultValue={item.min_team_size ?? ""} /></label>
    <label>Maximum team size<input name="max_team_size" type="number" min="1" defaultValue={item.max_team_size ?? ""} /></label>
    <label>Capacity<input name="capacity" type="number" min="1" defaultValue={item.capacity ?? ""} /></label>
    <label>Status<select name="status" defaultValue={item.status}><option>DRAFT</option><option>OPEN</option><option>CLOSED</option><option>INACTIVE</option></select></label>
    <label className="form-check"><input name="registration_open" type="checkbox" {...checked(item.registration_open)} /> Registration open</label>
    <label className="form-check"><input name="is_active" type="checkbox" {...checked(item.is_active)} /> Active</label>
    <label className="form-check"><input name="is_published" type="checkbox" {...checked(item.is_published)} /> Published</label>
    <label className="form-check"><input name="waitlist_enabled" type="checkbox" {...checked(item.waitlist_enabled)} /> Waitlist enabled</label>
    <button disabled={saving}>{saving ? "Saving…" : "Save Changes"}</button>{error && <p className="form-error" role="alert">{error}</p>}
  </form></main>;
}
