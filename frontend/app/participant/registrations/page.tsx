"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { listRegistrations, registrationStatus, type Registration } from "@/lib/registrations";

export default function MyRegistrations() {
  const [items, setItems] = useState<Registration[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { listRegistrations().then(setItems).catch((cause) => setError(cause instanceof Error ? cause.message : "Sign in to view registrations.")); }, []);
  return <main><p className="eyebrow">Participant / Registrations</p><h1>Registration history</h1>{error ? <p className="form-error" role="alert">{error}</p> : null}{!items.length && !error ? <p>No registrations yet.</p> : null}<div className="selection-list">{items.map((registration) => <article className="state-panel" key={registration.id}><h2>{registration.participations.map((participation) => participation.event_name ?? participation.event_code ?? "Event").join(" · ")}</h2><p>{registrationStatus(registration)} · ₹{registration.payment.amount_paise / 100}</p><p>Registration No: {registration.registration_number}</p><Link href={`/participant/registrations/${registration.id}`}>View registration</Link></article>)}</div></main>;
}
