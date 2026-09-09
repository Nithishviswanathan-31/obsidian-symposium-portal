"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { assignments, type Assignment } from "@/lib/judging";

export default function JudgePage() {
  const [items, setItems] = useState<Assignment[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { assignments().then(setItems).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load assigned events.")); }, []);
  return <main><p className="eyebrow">Judge</p><h1>Assigned events</h1>{error ? <p className="form-error" role="alert">{error}</p> : null}<ul>{items.filter((item) => item.is_active).map((item) => <li key={item.id}><Link href={`/judge/events/${item.event_id}`}>{item.event_name ?? item.event_code ?? "Assigned event"}</Link>{item.event_code ? ` · ${item.event_code}` : ""}</li>)}</ul></main>;
}
