"use client";

import { useEffect, useState } from "react";

import { adminRows, type AdminRow } from "@/lib/admin";

export default function AdminParticipants() {
  const [items, setItems] = useState<AdminRow[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { adminRows("participants").then(setItems).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load participants.")); }, []);
  return <main><p className="eyebrow">Admin / Participants</p><h1>Participants</h1>{error ? <p className="form-error" role="alert">{error}</p> : null}{!items.length && !error ? <p role="status">No participants found.</p> : null}<ul>{items.map((item, index) => <li key={String(item.id ?? item.user_id ?? index)}>{String(item.user_id ?? item.id ?? "Participant")}</li>)}</ul></main>;
}

