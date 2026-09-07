"use client";

import { useEffect, useState } from "react";

import { EventCard } from "@/components/ui/EventCard";
import { PageHeader } from "@/components/ui/PageHeader";
import { listEvents, type EventItem } from "@/lib/events";

export default function EventsPage() {
  const [items, setItems] = useState<EventItem[]>([]);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  useEffect(() => { listEvents().then((events) => { setItems(events); setState("ready"); }).catch(() => setState("error")); }, []);
  return <main className="listing-main"><PageHeader eyebrow="OBSIDIAN / Live programme" title="Explore events" description="Find the challenge that fits the way you think, build, and show up." />{state === "loading" ? <div className="event-grid-status" role="status">Loading the live programme…</div> : null}{state === "error" ? <div className="state-panel" role="alert"><strong>Events could not be loaded.</strong><p>Try again in a moment.</p></div> : null}{state === "ready" && !items.length ? <div className="state-panel"><strong>No published events are available.</strong><p>The catalogue will appear here when events are made public.</p></div> : null}<div className="premium-event-grid">{items.map((event) => <EventCard event={event} key={event.id} />)}</div></main>;
}
