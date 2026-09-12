"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { adminCategories, createAdminEvent, eventFormPayload } from "@/lib/events";

export default function NewEventPage() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [categories, setCategories] = useState<{id:string;name:string;description:string|null}[]>([]);

  useEffect(() => { void adminCategories().then(setCategories).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load event categories.")); }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setSaving(true);
    try { await createAdminEvent(eventFormPayload(event.currentTarget)); router.push("/admin/events"); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Event could not be created."); }
    finally { setSaving(false); }
  }

  return <main><p className="eyebrow">Admin / Events</p><h1>Create event</h1><p className="form-note">Configure the event details that the public View Event page will display. The standard fee is ₹150 per selected participant.</p><form className="auth-form" onSubmit={submit}>
    <label>Code<input name="code" required placeholder="BYTE-KNIGHT" /></label>
    <label>Name<input name="name" required /></label>
    <label>Short label<input name="short_label" required /></label>
    <label>Category<select name="category_id" required defaultValue=""><option value="" disabled>Select a category</option>{categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}</select></label>
    <label>Capability<select name="capability" defaultValue="INDIVIDUAL"><option>INDIVIDUAL</option><option>TEAM</option></select></label>
    <label>Fee (paise)<input name="fee_paise" type="number" min="0" step="1" required defaultValue="15000" aria-describedby="fee-note" /></label>
    <span id="fee-note" className="form-note">Server-authoritative: ₹150 = 15,000 paise.</span>
    <label>Description<textarea name="description" rows={4} /></label>
    <label>Eligibility<textarea name="eligibility" rows={4} /></label>
    <label>Environment<textarea name="environment" rows={3} /></label>
    <label>Duration / time control<textarea name="duration" rows={3} /></label>
    <label>Submission deadline<textarea name="submission_deadline" rows={2} /></label>
    <label>Mechanics<textarea name="mechanics" rows={4} /></label>
    <label>Rules<textarea name="rules" rows={4} /></label>
    <label>Restrictions<textarea name="restrictions" rows={4} /></label>
    <label>Judging / evaluation criteria<textarea name="judging" rows={4} /></label>
    <label>Minimum team size<input name="min_team_size" type="number" min="1" /></label>
    <label>Maximum team size<input name="max_team_size" type="number" min="1" /></label>
    <label>Capacity<input name="capacity" type="number" min="1" /></label>
    <label>Status<select name="status" defaultValue="DRAFT"><option>DRAFT</option><option>OPEN</option><option>CLOSED</option><option>INACTIVE</option></select></label>
    <label className="form-check"><input name="registration_open" type="checkbox" /> Registration open</label>
    <label className="form-check"><input name="is_active" type="checkbox" /> Active</label>
    <label className="form-check"><input name="is_published" type="checkbox" /> Published</label>
    <label className="form-check"><input name="waitlist_enabled" type="checkbox" /> Waitlist enabled</label>
    <button disabled={saving}>{saving ? "Saving…" : "Create event"}</button>{error && <p className="form-error" role="alert">{error}</p>}
  </form></main>;
}
