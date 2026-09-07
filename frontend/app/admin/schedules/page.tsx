"use client";

import { useEffect, useState } from "react";

import { adminEvents, type EventItem } from "@/lib/events";
import {
  adminSchedules,
  adminVenues,
  createSchedule,
  sendNotification,
  updateSchedule,
  type Schedule,
  type Venue,
} from "@/lib/admin";

type ScheduleDraft = {
  event_id: string;
  venue_id: string;
  event_date: string;
  start_time: string;
  end_time: string;
  room_or_hall: string;
  lunch_interval: string;
  snack_interval: string;
  is_published: boolean;
};

const emptyDraft: ScheduleDraft = {
  event_id: "", venue_id: "", event_date: "", start_time: "", end_time: "",
  room_or_hall: "", lunch_interval: "", snack_interval: "", is_published: false,
};

function toPayload(draft: ScheduleDraft) {
  return { ...draft, lunch_interval: draft.lunch_interval.trim() || null, snack_interval: draft.snack_interval.trim() || null };
}

function labelForEvent(events: EventItem[], eventId: string) {
  const event = events.find((item) => item.id === eventId);
  return event ? `${event.code} · ${event.name}` : eventId;
}

export default function AdminSchedulesPage() {
  const [items, setItems] = useState<Schedule[]>([]);
  const [events, setEvents] = useState<EventItem[]>([]);
  const [venues, setVenues] = useState<Venue[]>([]);
  const [draft, setDraft] = useState<ScheduleDraft>(emptyDraft);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [notifyId, setNotifyId] = useState<string | null>(null);
  const [recipientIds, setRecipientIds] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);
  const [notifying, setNotifying] = useState(false);

  async function load() {
    try {
      const [loadedSchedules, loadedEvents, loadedVenues] = await Promise.all([adminSchedules(), adminEvents(), adminVenues()]);
      setItems(loadedSchedules); setEvents(loadedEvents); setVenues(loadedVenues);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to load schedule management."); }
  }

  useEffect(() => {
    void Promise.all([adminSchedules(), adminEvents(), adminVenues()]).then(([loadedSchedules, loadedEvents, loadedVenues]) => {
      setItems(loadedSchedules); setEvents(loadedEvents); setVenues(loadedVenues);
    }).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load schedule management."));
  }, []);

  function edit(item: Schedule) {
    setEditingId(item.id);
    setDraft({ event_id: item.event_id, venue_id: item.venue_id, event_date: item.event_date, start_time: item.start_time.slice(0, 5), end_time: item.end_time.slice(0, 5), room_or_hall: item.room_or_hall, lunch_interval: item.lunch_interval ?? "", snack_interval: item.snack_interval ?? "", is_published: item.is_published });
    setNotifyId(null); setError(""); setMessage("");
  }

  function reset() { setEditingId(null); setDraft(emptyDraft); }

  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setMessage(""); setSaving(true);
    try {
      if (!draft.event_id || !draft.venue_id || !draft.event_date || !draft.start_time || !draft.end_time || !draft.room_or_hall.trim()) throw new Error("Event, venue, room/hall, date, start time and end time are required.");
      if (draft.start_time >= draft.end_time) throw new Error("End time must be after start time.");
      const payload = toPayload(draft);
      if (editingId) { await updateSchedule(editingId, payload); setMessage("Schedule updated."); }
      else { await createSchedule(payload); setMessage("Schedule created."); }
      reset(); await load();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Schedule could not be saved."); }
    finally { setSaving(false); }
  }

  const selectedForNotification = items.find((item) => item.id === notifyId);

  async function notifyParticipants(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!selectedForNotification) return;
    setError(""); setMessage(""); setNotifying(true);
    try {
      const ids = recipientIds.split(",").map((id) => id.trim()).filter(Boolean);
      if (!ids.length) throw new Error("Enter at least one participant user ID.");
      const venue = venues.find((item) => item.id === selectedForNotification.venue_id);
      const title = `Schedule update: ${labelForEvent(events, selectedForNotification.event_id)}`;
      const body = `${venue?.name ?? selectedForNotification.venue_id}, ${selectedForNotification.room_or_hall}, ${selectedForNotification.event_date}, ${selectedForNotification.start_time}–${selectedForNotification.end_time}`;
      await sendNotification(title, body, ids); setMessage("Notification sent through the existing Admin notification path."); setNotifyId(null); setRecipientIds("");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Notification could not be sent."); }
    finally { setNotifying(false); }
  }

  return (
    <main>
      <p className="eyebrow">Admin / Venue &amp; schedule management</p>
      <h1>Venue &amp; schedule management</h1>
      {error ? <p className="form-error" role="alert">{error}</p> : null}
      {message ? <p className="form-note" role="status">{message}</p> : null}
      <section className="auth-card" aria-labelledby="schedule-form-title">
        <p className="eyebrow">{editingId ? "Update schedule" : "Allocate an event"}</p>
        <h2 id="schedule-form-title">{editingId ? "Edit event schedule" : "Event allocation"}</h2>
        <form className="auth-form" onSubmit={save}>
          <label>Event<select value={draft.event_id} onChange={(event) => setDraft({ ...draft, event_id: event.target.value })} required><option value="">Select event</option>{events.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>
          <label>Venue<select value={draft.venue_id} onChange={(event) => setDraft({ ...draft, venue_id: event.target.value })} required><option value="">Select venue</option>{venues.filter((item) => item.is_active || item.id === draft.venue_id).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          <label>Room / hall<input value={draft.room_or_hall} onChange={(event) => setDraft({ ...draft, room_or_hall: event.target.value })} required /></label>
          <label>Date<input type="date" value={draft.event_date} onChange={(event) => setDraft({ ...draft, event_date: event.target.value })} required /></label>
          <label>Start time<input type="time" value={draft.start_time} onChange={(event) => setDraft({ ...draft, start_time: event.target.value })} required /></label>
          <label>End time<input type="time" value={draft.end_time} onChange={(event) => setDraft({ ...draft, end_time: event.target.value })} required /></label>
          <label>Lunch interval <span className="detail-muted">(optional)</span><input value={draft.lunch_interval} onChange={(event) => setDraft({ ...draft, lunch_interval: event.target.value })} /></label>
          <label>Snack interval <span className="detail-muted">(optional)</span><input value={draft.snack_interval} onChange={(event) => setDraft({ ...draft, snack_interval: event.target.value })} /></label>
          <label className="form-check"><input type="checkbox" checked={draft.is_published} onChange={(event) => setDraft({ ...draft, is_published: event.target.checked })} /> Publish schedule to participants</label>
          <div><button type="submit" disabled={saving}>{saving ? "Saving…" : editingId ? "Update schedule" : "Save allocation"}</button>{editingId ? <button className="text-button" type="button" onClick={reset}>Cancel edit</button> : null}</div>
        </form>
      </section>
      <section aria-labelledby="schedule-list-title">
        <p className="eyebrow">Existing allocations</p><h2 id="schedule-list-title">Schedules</h2>
        {!items.length && !error ? <p>No schedules configured.</p> : null}
        <div className="event-grid">{items.map((item) => <article className="event-card" key={item.id}>
          <p className="eyebrow">{item.is_published ? "Published" : "Draft"}</p><h3>{labelForEvent(events, item.event_id)}</h3>
          <p>{venues.find((venue) => venue.id === item.venue_id)?.name ?? item.venue_id} · {item.room_or_hall}</p><p>{item.event_date} · {item.start_time}–{item.end_time}</p>
          <button className="text-button" type="button" onClick={() => edit(item)}>Edit schedule</button>{item.is_published ? <>{" "}<button className="text-button" type="button" onClick={() => { setNotifyId(item.id); setRecipientIds(""); setError(""); }}>Notify participants</button></> : null}
        </article>)}</div>
      </section>
      {selectedForNotification ? <section className="auth-card" aria-labelledby="notify-schedule-title"><p className="eyebrow">Existing notification path</p><h2 id="notify-schedule-title">Notify affected participants</h2><p>Enter participant user IDs separated by commas. Notifications are sent only when you submit this form.</p><form className="auth-form" onSubmit={notifyParticipants}><label>Participant user IDs<input value={recipientIds} onChange={(event) => setRecipientIds(event.target.value)} placeholder="user-id-1, user-id-2" required /></label><div><button type="submit" disabled={notifying}>{notifying ? "Sending…" : "Send schedule update"}</button><button className="text-button" type="button" onClick={() => setNotifyId(null)}>Cancel</button></div></form></section> : null}
    </main>
  );
}
