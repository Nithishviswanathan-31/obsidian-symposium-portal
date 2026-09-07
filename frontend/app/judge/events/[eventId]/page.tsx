"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { criteria, participants } from "@/lib/judging";
import { publicSchedules, type Schedule } from "@/lib/admin";

type Participant = { id: string; event_id: string };

export default function JudgeEvent() {
  const { eventId } = useParams<{ eventId: string }>();
  const [items, setItems] = useState<Participant[]>([]);
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");

  useEffect(() => {
    Promise.all([criteria(eventId), participants(eventId), publicSchedules()])
      .then(([, loadedParticipants, loadedSchedules]) => {
        setItems(loadedParticipants);
        setSchedules(loadedSchedules.filter((schedule) => schedule.event_id === eventId));
        setState("ready");
      })
      .catch(() => setState("error"));
  }, [eventId]);

  return (
    <main>
      <p className="eyebrow">Judge / Event</p>
      <h1>{eventId}</h1>
      {state === "loading" ? <p role="status">Loading assigned participants…</p> : null}
      {state === "error" ? (
        <p className="form-error" role="alert">
          This event has no active evaluation criteria or is outside your assignment.
        </p>
      ) : null}
      {state === "ready" && schedules.length > 0 ? <section aria-labelledby="judge-schedule-title"><p className="eyebrow">Schedule</p><h2 id="judge-schedule-title">Event location</h2>{schedules.map((schedule) => <p key={schedule.id}>{schedule.venue_name ?? "Venue"} · {schedule.room_or_hall} · {schedule.event_date} · {schedule.start_time}–{schedule.end_time}</p>)}</section> : null}
      {state === "ready" && items.length === 0 ? <p>No assigned participants yet.</p> : null}
      {state === "ready" && items.length > 0 ? (
        <ul>
          {items.map((item) => (
            <li key={item.id}>
              <Link href={`/judge/events/${eventId}/participants/${item.id}`}>{item.id}</Link>
            </li>
          ))}
        </ul>
      ) : null}
    </main>
  );
}
