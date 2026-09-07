"use client";

import { useEffect, useState } from "react";

import { adminRows, type AdminRow } from "@/lib/admin";

export default function AdminRegistrations() {
  const [items, setItems] = useState<AdminRow[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { adminRows("registrations").then(setItems).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load registrations.")); }, []);
  return <main><p className="eyebrow">Admin / Registrations</p><h1>Registrations</h1>{error ? <p className="form-error" role="alert">{error}</p> : null}{!items.length && !error ? <p>No registrations yet.</p> : null}<ul>{items.map((item, index) => <li key={String(item.registration_number ?? index)}>{String(item.registration_number ?? "Registration")} · {String(item.status ?? "UNKNOWN")}</li>)}</ul></main>;
}

