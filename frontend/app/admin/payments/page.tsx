"use client";

import { useEffect, useState } from "react";

import { adminPaymentStatus, adminRows, type AdminRow } from "@/lib/admin";

const text = (row: AdminRow, key: string) => String(row[key] ?? "—");

export default function AdminPayments() {
  const [items, setItems] = useState<AdminRow[]>([]);
  const [error, setError] = useState("");
  const [paymentsEnabled, setPaymentsEnabled] = useState<boolean | null>(null);
  useEffect(() => {
    void adminRows("payments").then(setItems).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load payments."));
    void adminPaymentStatus().then((status) => setPaymentsEnabled(status.payments_enabled)).catch(() => setPaymentsEnabled(null));
  }, []);
  return <main><p className="eyebrow">Admin / Payments</p><h1>Payments</h1>{paymentsEnabled === false ? <section className="state-panel" role="status"><h2>ONLINE PAYMENT TEMPORARILY UNAVAILABLE</h2><p>Registration is available, but online payment is temporarily closed.</p></section> : null}{error ? <p className="form-error" role="alert">{error}</p> : null}{!items.length && !error ? <p>No payment records yet.</p> : null}{items.length ? <div className="table-wrap"><table><caption className="sr-only">Payment details</caption><thead><tr><th>Participant</th><th>College</th><th>Event</th><th>Team</th><th>Registration No.</th><th>Provider</th><th>Reference</th><th>Amount</th><th>Status</th><th>Date</th></tr></thead><tbody>{items.map((item, index) => <tr key={text(item, "registration_number") + index}><td>{text(item, "participant_name")}</td><td>{text(item, "college")}</td><td>{text(item, "event_name")}</td><td>{text(item, "team_name")}</td><td>{text(item, "registration_number")}</td><td>{text(item, "payment_provider")}</td><td>{text(item, "payment_reference")}</td><td>₹{Number(item.amount_paise ?? 0) / 100}</td><td>{text(item, "payment_status")}</td><td>{text(item, "payment_date")}</td></tr>)}</tbody></table></div> : null}</main>;
}
