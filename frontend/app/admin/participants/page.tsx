"use client";

import { useEffect, useState } from "react";

import { adminRows, type AdminRow } from "@/lib/admin";

export default function AdminParticipants() {
  const [items, setItems] = useState<AdminRow[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { adminRows("participants").then(setItems).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load participants.")); }, []);
  return <main><p className="eyebrow">Admin / Participants</p><h1>Participants</h1>{error ? <p className="form-error" role="alert">{error}</p> : null}{!items.length && !error ? <p role="status">No participants found.</p> : null}{items.length ? <div className="table-wrap"><table><caption className="sr-only">Participant registrations and academic details</caption><thead><tr><th>Name</th><th>Student ID</th><th>College</th><th>Department</th><th>Course</th><th>Year</th><th>Semester</th><th>Mobile</th><th>WhatsApp</th><th>Email</th><th>Events</th><th>Registration</th><th>Payment</th><th>Amount paid</th><th>Amount due</th><th>Source</th></tr></thead><tbody>{items.map((item, index) => <tr key={String(item.id ?? item.user_id ?? index)}><td>{String(item.full_name ?? "—")}</td><td>{String(item.student_id ?? "—")}</td><td>{String(item.college ?? "—")}</td><td>{String(item.department ?? "—")}</td><td>{String(item.course ?? "—")}</td><td>{String(item.year_of_study ?? "—")}</td><td>{String(item.semester ?? "—")}</td><td>{String(item.mobile ?? "—")}</td><td>{String(item.whatsapp ?? "—")}</td><td>{String(item.email ?? "—")}</td><td>{String(item.registered_events ?? "—")}</td><td>{String(item.registration_numbers ?? "—")} · {String(item.registration_status ?? "—")}</td><td>{String(item.payment_status ?? "—")}</td><td>₹{Number(item.amount_paid_paise ?? 0) / 100}</td><td>₹{Number(item.amount_due_paise ?? 0) / 100}</td><td>{String(item.registration_source ?? "—")}</td></tr>)}</tbody></table></div> : null}</main>;
}
