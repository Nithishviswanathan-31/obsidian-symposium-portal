"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { EventCard } from "@/components/ui/EventCard";
import { publicSchedules, type Schedule } from "@/lib/admin";
import { getEvent, type EventItem } from "@/lib/events";

function DetailSection({ title, value }: { title: string; value: string | null }) {
  if (!value) return null;
  return (
    <section className="detail-section">
      <p className="eyebrow">{title}</p>
      <p className="detail-value">{value}</p>
    </section>
  );
}

export default function EventDetailPage() {
  const params = useParams<{ eventCode: string }>();
  const [item, setItem] = useState<EventItem | null>(null);
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");

  useEffect(() => {
    if (!params.eventCode) return;
    Promise.all([getEvent(params.eventCode), publicSchedules()]).then(([event, loadedSchedules]) => {
      setItem(event);
      setSchedules(loadedSchedules.filter((schedule) => schedule.event_id === event.id));
      setState("ready");
    }).catch(() => setState("error"));
  }, [params.eventCode]);

  if (state === "loading") return <main className="detail-main"><div className="event-grid-status" role="status">Loading event…</div></main>;
  if (state === "error" || !item) return <main className="detail-main"><div className="state-panel"><strong>Event not found</strong><p>This event is not published or is no longer active.</p><Link href="/events">← Back to events</Link></div></main>;
  const hasAdditionalDetails = [item.description, item.eligibility, item.environment, item.duration, item.mechanics, item.rules, item.restrictions, item.judging].some(Boolean);

  return (
    <main className="detail-main">
      <Link className="back-link" href="/events">← All events</Link>
      <div className="detail-hero">
        <div>
          <p className="eyebrow">{item.code} · {item.capability === "TEAM" ? "Team entry" : "Individual entry"}</p>
          <h1>{item.name}</h1>
          <p className={item.description ? "page-lede" : "page-lede detail-muted"}>{item.description ?? "Description not configured."}</p>
        </div>
        <div className="detail-price"><span>Entry fee</span><strong>₹{item.fee_paise / 100}</strong><small>{item.fee_paise.toLocaleString()} paise</small></div>
      </div>
      <div className="detail-grid">
        <section className="detail-copy" aria-label="Event information">
          <DetailSection title="Description" value={item.description} />
          <DetailSection title="Eligibility" value={item.eligibility} />
          <DetailSection title="Environment" value={item.environment} />
          <DetailSection title="Duration / time control" value={item.duration} />
          <DetailSection title="Mechanics" value={item.mechanics} />
          <DetailSection title="Rules" value={item.rules} />
          <DetailSection title="Restrictions" value={item.restrictions} />
          <DetailSection title="Judging / evaluation" value={item.judging} />
          {!hasAdditionalDetails ? <p className="detail-muted">Additional event details are not configured.</p> : null}
          {schedules.length ? <section className="detail-section" aria-labelledby="schedule-title">
            <p className="eyebrow">Schedule</p>
            <h2 id="schedule-title">When and where</h2>
            {schedules.map((schedule) => <div className="detail-fact" key={schedule.id}>
              <span>{schedule.venue_name ?? "Venue"} · {schedule.room_or_hall}</span>
              <strong>{schedule.event_date} · {schedule.start_time}–{schedule.end_time}</strong>
            </div>)}
          </section> : null}
        </section>
        <aside className="detail-aside" aria-label="Event registration details">
          <div className="detail-fact"><span>Entry mode</span><strong>{item.capability === "TEAM" ? "Team" : "Individual"}</strong></div>
          {item.capability === "TEAM" ? <div className="detail-fact"><span>Team size</span><strong>{item.min_team_size ?? "Not configured"}–{item.max_team_size ?? "Not configured"}</strong></div> : null}
          <div className="detail-fact"><span>Registration</span><strong>{item.registration_open ? "Open" : "Closed"}</strong></div>
          <div className="detail-fact"><span>Event status</span><strong>{item.status}</strong></div>
          {item.capacity !== null ? <div className="detail-fact"><span>Capacity</span><strong>{item.capacity}</strong></div> : null}
          {item.waitlist_enabled ? <div className="detail-fact"><span>Waitlist</span><strong>Available</strong></div> : null}
          <Link className="button button-primary full-width" href="/register">Create participant account <span aria-hidden="true">→</span></Link>
        </aside>
      </div>
      <div className="related-event"><EventCard event={item} compact /></div>
    </main>
  );
}
