"use client";

import { useEffect, useState } from "react";

import { EventCard } from "@/components/ui/EventCard";
import { listEvents, type EventItem } from "@/lib/events";

export function LiveEventGrid({ limit }: { limit?: number }) {
  const [events, setEvents] = useState<EventItem[]>([]);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");

  useEffect(() => {
    let current = true;
    listEvents().then((items) => { if (current) { setEvents(items); setState("ready"); } }).catch(() => { if (current) setState("error"); });
    return () => { current = false; };
  }, []);

  if (state === "loading") return <div className="event-grid-status" role="status">Loading the live programme…</div>;
  if (state === "error") return <div className="state-panel" role="alert"><strong>The programme is unavailable right now.</strong><p>Refresh in a moment to reconnect with the live event catalogue.</p></div>;
  if (!events.length) return <div className="state-panel"><strong>No public events yet.</strong><p>The programme will appear here when an event is published.</p></div>;
  return <div className="premium-event-grid">{events.slice(0, limit).map((event) => <EventCard event={event} key={event.id} />)}</div>;
}
