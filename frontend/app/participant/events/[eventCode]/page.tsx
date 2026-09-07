"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { publicSchedules, type Schedule } from "@/lib/admin";
import { getEvent, type EventItem } from "@/lib/events";

export default function ParticipantEvent() {
  const { eventCode } = useParams<{ eventCode: string }>();
  const [item, setItem] = useState<EventItem | null>(null);
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([getEvent(eventCode), publicSchedules()]).then(([event, loadedSchedules]) => {
      setItem(event);
      setSchedules(loadedSchedules.filter((schedule) => schedule.event_id === event.id));
    }).catch(() => setError("Event unavailable or not published."));
  }, [eventCode]);

  return <main>
    {error ? <p className="form-error" role="alert">{error}</p> : null}
    {!error && !item ? <p role="status">Loading event…</p> : null}
    {item ? <>
      <p className="eyebrow">{item.code} · {item.capability}</p><h1>{item.name}</h1><p>{item.description ?? "Description not configured."}</p><p>Fee shown by server: ₹{item.fee_paise / 100}</p>
      {schedules.length ? <section aria-labelledby="participant-schedule-title"><p className="eyebrow">Schedule</p><h2 id="participant-schedule-title">When and where</h2>{schedules.map((schedule) => <p key={schedule.id}>{schedule.venue_name ?? "Venue not configured"} · {schedule.room_or_hall} · {schedule.event_date} · {schedule.start_time}–{schedule.end_time}</p>)}</section> : null}
    </> : null}
  </main>;
}
