"use client";

import { useEffect, useState } from "react";

import { adminVenues, createVenue, updateVenue, type Venue } from "@/lib/admin";

type VenueDraft = { name: string; description: string; capacity: string; is_active: boolean };
const emptyDraft: VenueDraft = { name: "", description: "", capacity: "", is_active: true };

function toPayload(draft: VenueDraft) {
  return {
    name: draft.name.trim(),
    description: draft.description.trim() || null,
    capacity: draft.capacity.trim() ? Number(draft.capacity) : null,
    is_active: draft.is_active,
  };
}

export default function AdminVenues() {
  const [items, setItems] = useState<Venue[]>([]);
  const [draft, setDraft] = useState<VenueDraft>(emptyDraft);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);

  async function load() {
    try { setItems(await adminVenues()); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to load venues."); }
  }

  useEffect(() => {
    void adminVenues().then(setItems).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load venues."));
  }, []);

  function edit(item: Venue) {
    setEditingId(item.id);
    setDraft({ name: item.name, description: item.description ?? "", capacity: item.capacity?.toString() ?? "", is_active: item.is_active });
    setMessage("");
    setError("");
  }

  function reset() {
    setEditingId(null);
    setDraft(emptyDraft);
  }

  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setMessage("");
    setSaving(true);
    try {
      const payload = toPayload(draft);
      if (!payload.name) throw new Error("Venue name is required.");
      if (editingId) {
        await updateVenue(editingId, payload);
        setMessage("Venue updated.");
      } else {
        await createVenue(payload);
        setMessage("Venue created.");
      }
      reset();
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Venue could not be saved.");
    } finally { setSaving(false); }
  }

  return (
    <main>
      <p className="eyebrow">Admin / Venues</p>
      <h1>Venue management</h1>
      {error ? <p className="form-error" role="alert">{error}</p> : null}
      {message ? <p className="form-note" role="status">{message}</p> : null}
      <section className="auth-card" aria-labelledby="venue-form-title">
        <p className="eyebrow">{editingId ? "Update venue" : "Create venue"}</p>
        <h2 id="venue-form-title">{editingId ? "Edit venue details" : "Add a venue"}</h2>
        <form className="auth-form" onSubmit={save}>
          <label>Venue name<input value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} required /></label>
          <label>Description<textarea value={draft.description} onChange={(event) => setDraft({ ...draft, description: event.target.value })} rows={3} /></label>
          <label>Capacity<input type="number" min="1" value={draft.capacity} onChange={(event) => setDraft({ ...draft, capacity: event.target.value })} /></label>
          <label className="form-check"><input type="checkbox" checked={draft.is_active} onChange={(event) => setDraft({ ...draft, is_active: event.target.checked })} /> Active / available</label>
          <div>
            <button type="submit" disabled={saving}>{saving ? "Saving…" : editingId ? "Update venue" : "Create venue"}</button>
            {editingId ? <button className="text-button" type="button" onClick={reset}>Cancel edit</button> : null}
          </div>
        </form>
      </section>
      <section aria-labelledby="venue-list-title">
        <p className="eyebrow">Existing venues</p>
        <h2 id="venue-list-title">Venues</h2>
        {!items.length && !error ? <p>No venues configured.</p> : null}
        <ul>{items.map((item) => <li key={item.id}>{item.name} · {item.is_active ? "Active" : "Inactive"}{item.capacity ? ` · Capacity ${item.capacity}` : ""} <button className="text-button" type="button" onClick={() => edit(item)}>Edit</button></li>)}</ul>
      </section>
    </main>
  );
}
