"use client";

import { FormEvent, useEffect, useState } from "react";

import { adminEvents, type EventItem } from "@/lib/events";
import {
  adminAssignments,
  adminJudges,
  createAssignment,
  createCriteria,
  createJudge,
  type Assignment,
  type JudgeProfile,
} from "@/lib/judging";

export default function AdminJudging() {
  const [judges, setJudges] = useState<JudgeProfile[]>([]);
  const [events, setEvents] = useState<EventItem[]>([]);
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [creating, setCreating] = useState(false);
  const [assigning, setAssigning] = useState(false);
  const [judgeId, setJudgeId] = useState("");
  const [eventId, setEventId] = useState("");
  const [criteriaTitle, setCriteriaTitle] = useState("");
  const [criteriaItems, setCriteriaItems] = useState('[{"id":"quality","maximum_score":10,"weight":1}]');

  useEffect(() => {
    Promise.all([adminJudges(), adminEvents(), adminAssignments()])
      .then(([loadedJudges, loadedEvents, loadedAssignments]) => {
        setJudges(loadedJudges);
        setEvents(loadedEvents);
        setAssignments(loadedAssignments);
        setJudgeId(loadedJudges[0]?.id ?? "");
        setEventId(loadedEvents[0]?.id ?? "");
      })
      .catch(() => setError("Admin access required."));
  }, []);

  async function submitJudge(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    setError("");
    setMessage("");
    setCreating(true);
    const form = new FormData(event.currentTarget);
    try {
      const created = await createJudge({
        full_name: String(form.get("full_name") ?? ""),
        email: String(form.get("email") ?? ""),
        password: String(form.get("password") ?? ""),
      });
      const latestJudges = await adminJudges();
      setJudges(latestJudges);
      setJudgeId(created.id);
      setMessage(`Judge account created for ${created.full_name}. Assign an event below.`);
      formElement.reset();
    } catch {
      setError("Judge account could not be created. Check the details or email address.");
    } finally {
      setCreating(false);
    }
  }

  async function submitAssignment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!judgeId || !eventId) return;
    setError("");
    setMessage("");
    setAssigning(true);
    try {
      const created = await createAssignment({ judge_id: judgeId, event_id: eventId });
      setAssignments((current) => [...current, created]);
      setMessage("Judge assignment created.");
    } catch {
      setError("Assignment could not be created. It may already exist.");
    } finally {
      setAssigning(false);
    }
  }

  async function submitCriteria(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!eventId) return;
    setError("");
    setMessage("");
    try {
      const items = JSON.parse(criteriaItems);
      if (!Array.isArray(items) || items.length === 0) throw new Error("criteria");
      await createCriteria(eventId, { title: criteriaTitle, items });
      setMessage("Evaluation criteria saved.");
    } catch {
      setError("Evaluation criteria could not be saved. Use a valid non-empty JSON array.");
    }
  }

  return (
    <main>
      <p className="eyebrow">Admin / Judging</p>
      <h1>Judge management</h1>
      {error ? <p className="form-error" role="alert">{error}</p> : null}
      {message ? <p className="form-note" role="status">{message}</p> : null}

      <section className="auth-card" aria-labelledby="create-judge-title">
        <p className="eyebrow">Provision access</p>
        <h2 id="create-judge-title">Create Judge account</h2>
        <form className="auth-form" onSubmit={submitJudge}>
          <label>Full name<input name="full_name" autoComplete="name" required /></label>
          <label>Email<input name="email" type="email" autoComplete="email" required /></label>
          <label>Password<input name="password" type="password" autoComplete="new-password" minLength={12} required /></label>
          <p className="form-note">The password is used only to create the account and is never returned.</p>
          <button type="submit" disabled={creating}>{creating ? "Creating Judge…" : "Create Judge"}</button>
        </form>
      </section>

      <section aria-labelledby="judge-list-title">
        <p className="eyebrow">Judge Management</p>
        <h2 id="judge-list-title">Judge profiles</h2>
        <ul>
          {judges.map((judge) => <li key={judge.id}>{judge.display_name} · {judge.active ? "Active" : "Inactive"}</li>)}
        </ul>
      </section>

      <section aria-labelledby="assignment-title">
        <p className="eyebrow">Assignment scope</p>
        <h2 id="assignment-title">Assign an event</h2>
        <form className="auth-form" onSubmit={submitAssignment}>
          <label>Judge<select value={judgeId} onChange={(event) => setJudgeId(event.target.value)} required>
            <option value="">Select a Judge</option>
            {judges.map((judge) => <option value={judge.id} key={judge.id}>{judge.display_name}</option>)}
          </select></label>
          <label>Event<select value={eventId} onChange={(event) => setEventId(event.target.value)} required>
            <option value="">Select an event</option>
            {events.map((item) => <option value={item.id} key={item.id}>{item.code} · {item.name}</option>)}
          </select></label>
          <button type="submit" disabled={assigning || !judgeId || !eventId}>{assigning ? "Assigning…" : "Assign event"}</button>
        </form>
        <ul>
          {assignments.map((assignment) => <li key={assignment.id}>{assignment.event_name ?? assignment.event_code ?? "Event"} · {assignment.is_active ? "Active" : "Inactive"}</li>)}
        </ul>
      </section>

      <section aria-labelledby="criteria-title">
        <p className="eyebrow">Evaluation</p>
        <h2 id="criteria-title">Event criteria</h2>
        <form className="auth-form" onSubmit={submitCriteria}>
          <label>Event<select value={eventId} onChange={(event) => setEventId(event.target.value)} required>
            <option value="">Select an event</option>
            {events.map((item) => <option value={item.id} key={item.id}>{item.code} · {item.name}</option>)}
          </select></label>
          <label>Criteria title<input value={criteriaTitle} onChange={(event) => setCriteriaTitle(event.target.value)} required /></label>
          <label>Criteria items (JSON array)<textarea value={criteriaItems} onChange={(event) => setCriteriaItems(event.target.value)} rows={5} required aria-describedby="criteria-help" /></label>
          <p id="criteria-help" className="form-note">Each item needs an id, maximum_score, and weight.</p>
          <button type="submit" disabled={!eventId || !criteriaTitle.trim()}>Save criteria</button>
        </form>
      </section>
    </main>
  );
}
