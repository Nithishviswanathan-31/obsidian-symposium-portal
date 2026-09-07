"use client";

import { useEffect, useState } from "react";

import { adminDashboard } from "@/lib/admin";

export default function AdminDashboard() {
  const [stats, setStats] = useState<Record<string, number> | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { adminDashboard().then(setStats).catch((cause) => setError(cause instanceof Error ? cause.message : "Admin access required.")); }, []);
  return <main><p className="eyebrow">Admin</p><h1>Operations dashboard</h1>{error ? <p className="form-error" role="alert">{error}</p> : null}{!stats && !error ? <p role="status">Loading dashboard…</p> : null}{stats ? <div className="event-grid">{Object.entries(stats).map(([key, value]) => <article className="event-card" key={key}><p className="eyebrow">{key.replaceAll("_", " ")}</p><h2>{value}</h2></article>)}</div> : null}</main>;
}

