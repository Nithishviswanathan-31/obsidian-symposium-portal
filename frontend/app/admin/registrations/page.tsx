"use client";

import { useEffect, useState } from "react";

import { adminRows, type AdminRow } from "@/lib/admin";

const text = (row: AdminRow, key: string) => String(row[key] ?? "—");

export default function AdminRegistrations() {
  const [items, setItems] = useState<AdminRow[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { adminRows("registrations").then(setItems).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load registrations.")); }, []);
  return <main><p className="eyebrow">Admin / Registrations</p><h1>Registrations</h1>{error ? <p className="form-error" role="alert">{error}</p> : null}{!items.length && !error ? <p>No registrations yet.</p> : null}{items.length ? <div className="table-wrap"><table><caption className="sr-only">Registration details</caption><thead><tr><th>Participant</th><th>College</th><th>Event</th><th>Team</th><th>Registration No.</th><th>Registration</th><th>Payment</th><th>Paid</th><th>Due</th><th>Source</th><th>Created</th></tr></thead><tbody>{items.map((item, index) => <tr key={text(item, "registration_number") + index}><td>{text(item, "participant_name")}</td><td>{text(item, "college")}</td><td>{text(item, "event_name")}</td><td>{text(item, "team_name")}</td><td>{text(item, "registration_number")}</td><td>{text(item, "registration_status")}</td><td>{text(item, "payment_status")}</td><td>₹{Number(item.amount_paid_paise ?? 0) / 100}</td><td>₹{Number(item.amount_due_paise ?? 0) / 100}</td><td>{text(item, "source")}</td><td>{text(item, "created_at")}</td></tr>)}</tbody></table></div> : null}</main>;
}
