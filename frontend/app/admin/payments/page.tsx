"use client";

import { useEffect, useState } from "react";

import { adminRows, type AdminRow } from "@/lib/admin";

export default function AdminPayments() {
  const [items, setItems] = useState<AdminRow[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { adminRows("payments").then(setItems).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load payments.")); }, []);
  return <main><p className="eyebrow">Admin / Payments</p><h1>Payments</h1>{error ? <p className="form-error" role="alert">{error}</p> : null}{!items.length && !error ? <p>No payment records yet.</p> : null}<ul>{items.map((item, index) => <li key={String(item.id ?? index)}>₹{Number(item.amount_paise ?? 0) / 100} · {String(item.status ?? "UNKNOWN")}</li>)}</ul></main>;
}

