"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { getRegistration, registrationStatus, type Registration } from "@/lib/registrations";
export default function RegistrationDetail() {
  const { registrationId } = useParams<{ registrationId: string }>();
  const [item, setItem] = useState<Registration | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { getRegistration(registrationId).then(setItem).catch((error) => setError(error.message)); }, [registrationId]);
  if (!item) return <main><p role="status">{error || "Loading registration…"}</p></main>;
  return <main><h1>{item.participations.map((part) => part.event_name).join(" · ")}</h1><p>{registrationStatus(item)}</p><p>Registration No: {item.registration_number}</p><p>{item.participant_name} · {item.college}</p><p>Amount: ₹{item.payment.amount_paise / 100}</p>{item.participations.map((part) => <section className="state-panel" key={part.id}><h2>{part.event_name}</h2><p>{part.participation_type}{part.team_name ? ` · Team: ${part.team_name}` : ""}</p><p>Selected Members: {part.roster_names.join(", ")}</p></section>)}<Link href={`/participant/registrations/${registrationId}/payment`}>{item.payment.status === "PAID" ? "View Receipt" : "View Payment"}</Link></main>;
}
