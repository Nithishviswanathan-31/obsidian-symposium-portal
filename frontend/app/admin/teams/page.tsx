"use client";

import { useEffect, useState } from "react";

import { adminRows, type AdminRow } from "@/lib/admin";

export default function AdminTeams() {
  const [items, setItems] = useState<AdminRow[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { adminRows("teams").then(setItems).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load teams.")); }, []);
  return <main><p className="eyebrow">Admin / Teams</p><h1>Teams</h1>{error ? <p className="form-error" role="alert">{error}</p> : null}{!items.length && !error ? <p>No teams found.</p> : null}<ul>{items.map((item, index) => <li key={String(item.id ?? index)}>{String(item.name ?? "Unnamed team")} · {String(item.owner_user_id ?? "Unknown owner")}</li>)}</ul></main>;
}

