import Link from "next/link";

import type { EventItem } from "@/lib/events";

export function EventCard({ event, compact = false }: { event: EventItem; compact?: boolean }) {
  return (
    <article className={`premium-event-card ${compact ? "compact" : ""}`}>
      <div className="event-card-meta"><span>{event.code}</span><span>{event.capability === "TEAM" ? "Team entry" : "Individual entry"}</span></div>
      <h3>{event.name}</h3>
      <p>{event.description ?? "Read the brief, build your entry, and bring your point of view."}</p>
      <div className="event-card-foot"><strong>₹{event.fee_paise / 100}</strong><Link href={`/events/${event.code}`}>View event <span aria-hidden="true">↗</span></Link></div>
    </article>
  );
}
