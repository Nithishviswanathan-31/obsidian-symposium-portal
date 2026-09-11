"use client";
import Image from "next/image";
import { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import { readPaymentImage, viewProof, type ManualReview, type PaymentSettings } from "@/lib/manual-payments";
export default function AdminPayments() {
  const [items, setItems] = useState<ManualReview[]>([]);
  const [settings, setSettings] = useState<PaymentSettings | null>(null);
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  useEffect(() => { Promise.all([apiRequest<ManualReview[]>("/api/v1/admin/manual-payments"), apiRequest<PaymentSettings>("/api/v1/admin/payment-settings")]).then(([payments, config]) => { setItems(payments); setHasMore(payments.length === 100); setSettings(config); }).catch((error) => setMessage(error.message)); }, []);
  async function loadMore() {
    if (!items.length) return;
    setBusy(true);
    try {
      const next = await apiRequest<ManualReview[]>(`/api/v1/admin/manual-payments?after=${encodeURIComponent(items[items.length - 1].id)}`);
      setItems((current) => [...current, ...next]); setHasMore(next.length === 100);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Unable to load more payments."); }
    finally { setBusy(false); }
  }
  async function review(id: string, action: "APPROVE" | "REJECT") {
    if (action === "REJECT" && !reasons[id]?.trim()) { setMessage("A rejection reason is required."); return; }
    setBusy(true);
    try { await apiRequest(`/api/v1/admin/manual-payments/${id}/review`, { method: "POST", body: JSON.stringify({ action, reason: reasons[id] ?? "" }) }); const refreshed = await apiRequest<ManualReview[]>("/api/v1/admin/manual-payments"); setItems(refreshed); setHasMore(refreshed.length === 100); setMessage(action === "APPROVE" ? "Payment approved." : "Payment rejected."); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Review failed."); }
    finally { setBusy(false); }
  }
  async function saveSettings() {
    if (!settings) return;
    setBusy(true);
    const { upi_id, payee_name, payment_mobile, instructions, qr_image } = settings;
    try { setSettings(await apiRequest<PaymentSettings>("/api/v1/admin/payment-settings", { method: "PUT", body: JSON.stringify({ upi_id, payee_name, payment_mobile, instructions, qr_image }) })); setMessage("Payment settings saved."); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Settings could not be saved."); }
    finally { setBusy(false); }
  }
  return <main><h1>MANUAL PAYMENT VERIFICATION</h1><p>Verify the student, event, amount, UTR, screenshot and submission time against the organizer’s actual PhonePe / UPI transaction history before approving.</p><p>Cashfree online payments are disabled.</p>{message ? <p role="status">{message}</p> : null}
    {!items.length ? <p>No pending manual payment submissions.</p> : null}
    {hasMore ? <button disabled={busy} onClick={() => void loadMore()}>Load more pending payments</button> : null}
    {items.map((item) => <article className="state-panel" key={item.id}><h2>Payment for: {item.events.map((event) => event.event_name).join(" · ")}</h2><h3>{item.participant_name}</h3><p>College: {item.college}</p><p>Department: {item.department} · Course: {item.course}</p><p>Student ID / Register Number: {item.student_id}</p><p>Mobile: {item.contact_phone} · Email: {item.email}</p><p>Registration No: {item.registration_number} · {item.registration_status.replaceAll("_", " ")}</p>{item.events.map((event, index) => <section key={index}><h3>{event.event_name}</h3><p>Participation Type: {event.participation_type} · Team: {event.team_name || "Not applicable"}</p><p>Selected Event Members: {event.roster_names}</p><p>Event Amount: ₹{event.selected_member_count * 200}</p></section>)}<p>Amount Submitted: ₹{item.amount_paise / 100} · Amount Due: ₹{item.amount_due_paise / 100}</p><p>Payment Method: {item.provider}</p><p>UTR / Transaction ID: {item.utr || "Not supplied"}</p><p>Submitted At: {new Date(item.submitted_at).toLocaleString()}</p><p>Verification Status: {item.status.replaceAll("_", " ")}</p>{item.has_screenshot ? <button onClick={() => void viewProof(item.id, true).catch((error) => setMessage(error.message))}>View Screenshot</button> : <p>Screenshot: Not supplied</p>}{item.status === "PENDING_VERIFICATION" ? <><p>Approval confirms that you have found the matching payment in the organizer’s transaction history.</p><button disabled={busy} onClick={() => void review(item.id, "APPROVE")}>APPROVE PAYMENT</button><label>Rejection reason<input maxLength={1000} value={reasons[item.id] ?? ""} onChange={(event) => setReasons({ ...reasons, [item.id]: event.target.value })} /></label><button disabled={busy || !reasons[item.id]?.trim()} onClick={() => void review(item.id, "REJECT")}>REJECT PAYMENT</button></> : <p>{item.rejection_reason}</p>}</article>)}
    {settings ? <details><summary>Organizer payment settings</summary><form onSubmit={(event) => { event.preventDefault(); void saveSettings(); }}>{([['upi_id', 'UPI ID'], ['payee_name', 'Payee Name'], ['payment_mobile', 'Payment Mobile'], ['instructions', 'Payment Instructions']] as const).map(([key, label]) => <label key={key}>{label}<input required value={settings[key]} onChange={(event) => setSettings({ ...settings, [key]: event.target.value })} /></label>)}<Image src={settings.qr_image} width={240} height={300} unoptimized style={{ objectFit: "contain" }} alt="Organizer QR preview" /><label>Replace QR image (exact PNG/JPEG, up to 700 KiB)<input type="file" accept="image/png,image/jpeg" disabled={busy} onChange={(event) => { const file = event.target.files?.[0]; if (file) { setBusy(true); void readPaymentImage(file).then((qr_image) => setSettings({ ...settings, qr_image })).catch((error) => setMessage(error.message)).finally(() => setBusy(false)); } }} /></label><button disabled={busy}>Save payment settings</button></form></details> : null}
  </main>;
}
