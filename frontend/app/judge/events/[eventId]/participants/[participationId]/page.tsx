"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { listEvents, type EventItem } from "@/lib/events";
import { criteria as loadCriteria, getScore, saveScore, submitScore, type Criteria, type ScoreSubmission } from "@/lib/judging";

export default function ScorePage() {
  const { eventId, participationId } = useParams<{ eventId: string; participationId: string }>();
  const [rubric, setRubric] = useState<Criteria | null>(null);
  const [event, setEvent] = useState<EventItem | null>(null);
  const [submission, setSubmission] = useState<ScoreSubmission | null>(null);
  const [scores, setScores] = useState<Record<string, number>>({});
  const [notes, setNotes] = useState("");
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!eventId || !participationId) return;
    Promise.all([loadCriteria(eventId), getScore(participationId), listEvents()])
      .then(([loadedRubric, loadedSubmission, events]) => {
        setRubric(loadedRubric);
        setSubmission(loadedSubmission);
        setEvent(events.find((candidate) => candidate.id === eventId) ?? null);
        setScores(loadedSubmission?.scores ?? {});
        setNotes(loadedSubmission?.notes ?? "");
        setState("ready");
      })
      .catch(() => setState("error"));
  }, [eventId, participationId]);

  async function persist(submit: boolean) {
    if (!rubric) return;
    setMessage("");
    setSaving(true);
    try {
      const next = submit
        ? await submitScore(participationId, scores, notes)
        : await saveScore(participationId, scores, notes);
      setSubmission(next);
      setMessage(submit ? "Score submitted." : "Draft saved.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Score could not be saved.");
    } finally {
      setSaving(false);
    }
  }

  if (state === "loading") return <main><p className="eyebrow">Score entry</p><p role="status">Loading the active criteria…</p></main>;
  if (state === "error" || !rubric) return <main><p className="eyebrow">Score entry</p><p className="form-error" role="alert">The assigned event criteria could not be loaded.</p></main>;

  return <main>
    <p className="eyebrow">Judge / Score entry</p>
    <h1>{event?.name ?? event?.code ?? "Assigned event"}</h1>
    <p className="form-note">{event?.code ? `${event.code} · ` : ""}Participation reference: {participationId}. Criteria version {rubric.criteria_version}. The server calculates the weighted total.</p>
    <section className="auth-card" aria-labelledby="criteria-title">
      <h2 id="criteria-title">{rubric.title}</h2>
      <div className="auth-form">
        {rubric.items.map((item) => <label key={item.id}>
          {item.id} · maximum {item.maximum_score} · weight {item.weight}
          <input
            type="number"
            min={0}
            max={item.maximum_score}
            value={scores[item.id] ?? ""}
            disabled={submission?.status === "SUBMITTED" || submission?.status === "FINALIZED"}
            onChange={(event) => setScores((current) => ({ ...current, [item.id]: Number(event.target.value) }))}
          />
        </label>)}
        <label>Notes<textarea value={notes} disabled={submission?.status === "SUBMITTED" || submission?.status === "FINALIZED"} onChange={(event) => setNotes(event.target.value)} /></label>
      </div>
      {submission ? <p className="form-note">Current state: {submission.status} · server total {submission.total_score}</p> : null}
      {message ? <p className="form-note" role="status">{message}</p> : null}
      <p><button type="button" disabled={saving || submission?.status === "SUBMITTED" || submission?.status === "FINALIZED"} onClick={() => void persist(false)}>Save draft</button>{" "}<button type="button" disabled={saving || submission?.status === "SUBMITTED" || submission?.status === "FINALIZED"} onClick={() => void persist(true)}>Submit score</button></p>
    </section>
  </main>;
}
