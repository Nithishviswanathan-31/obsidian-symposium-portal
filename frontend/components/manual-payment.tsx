"use client";

import Image from "next/image";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { getRegistration, registrationStatus, type Registration } from "@/lib/registrations";
import { getManualPayment, readPaymentImage, submitManualPayment, viewProof, type ManualDetail } from "@/lib/manual-payments";

export default function ManualPaymentPage() {
  const { registrationId } = useParams<{ registrationId: string }>();
  const [item, setItem] = useState<Registration | null>(null);
  const [detail, setDetail] = useState<ManualDetail | null>(null);
  const [utr, setUtr] = useState("");
  const [screenshot, setScreenshot] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [qrMissing, setQrMissing] = useState(false);
  useEffect(() => { Promise.all([getRegistration(registrationId), getManualPayment(registrationId)]).then(([registration, manual]) => { setItem(registration); setDetail(manual); }).catch((error) => setMessage(error instanceof Error ? error.message : "Unable to load payment.")); }, [registrationId]);
  async function submit() {
    if (!utr.trim() && !screenshot) { setMessage("Provide a UTR / Transaction ID OR a payment screenshot. At least one is required."); return; }
    setBusy(true);
    try {
      setDetail(await submitManualPayment(registrationId, utr.trim(), screenshot));
      setItem(await getRegistration(registrationId));
      setMessage("Your payment has been submitted and is waiting for Admin verification.");
    } catch (error) { setMessage(error instanceof Error ? error.message : "Unable to submit payment."); }
    finally { setBusy(false); }
  }
  if (!item || !detail) return <main><h1>PAYMENT</h1><p role="status">{message || "Loading payment…"}</p></main>;
  const payment = detail.payment;
  const settings = detail.settings;
  const paid = item.payment.status === "PAID";
  const pending = item.payment.status === "PENDING_VERIFICATION";
  const payable = ["PENDING", "REJECTED"].includes(item.payment.status) && settings.manual_payment_enabled;
  const receipt = payment?.receipt;
  return <main><h1>{paid ? "PAYMENT COMPLETED" : "PAYMENT"}</h1>
    <section className="state-panel"><h2>Registered Events</h2>{item.participations.map((part) => <div key={part.id}><h3>{part.event_name ?? part.event_code}</h3><p>{part.participation_type}{part.team_name ? ` · Team: ${part.team_name}` : ""}</p><p>Selected Participants: {part.roster_names.join(", ")}</p><p>₹{part.roster_count * 200}</p></div>)}<p>Registration No: {item.registration_number}</p><p>{registrationStatus(item)}</p><p>Amount Due: ₹{(item.payment.amount_paise - item.payment.amount_paid_paise) / 100}</p></section>
    {pending ? <section className="state-panel"><h2>PAYMENT VERIFICATION PENDING</h2><p>Your payment has been submitted and is waiting for Admin verification.</p></section> : null}
    {payment ? <section className="state-panel">{payment.status === "REJECTED" ? <><h2>PAYMENT REJECTED</h2><p>Reason: {payment.rejection_reason}</p></> : null}<p>UTR / Transaction ID: {payment.utr || "Not supplied"}</p><p>Submitted: {new Date(payment.submitted_at).toLocaleString()}</p><p>Screenshot: {payment.has_screenshot ? "Submitted" : "Not supplied"}</p>{payment.has_screenshot ? <button onClick={() => void viewProof(payment.id).catch((error) => setMessage(error.message))}>View Screenshot</button> : null}</section> : null}
    {payable ? <><section className="state-panel"><h2>PAY TO</h2>{qrMissing ? <p role="alert">Official QR image is unavailable. Use the UPI ID below.</p> : <Image src={settings.qr_image} alt="Official PhonePe payment QR" width={320} height={400} unoptimized style={{ objectFit: "contain", maxWidth: "100%" }} onError={() => setQrMissing(true)} />}<p>UPI ID: {settings.upi_id}</p><p>Payee Name: {settings.payee_name}</p><p>Payment Mobile: {settings.payment_mobile}</p><button onClick={() => void navigator.clipboard.writeText(settings.upi_id).then(() => setMessage("UPI ID copied.")).catch(() => setMessage("Unable to copy. Select and copy the UPI ID above."))}>Copy UPI ID</button><p>{settings.instructions}</p></section>
      <form className="state-panel" onSubmit={(event) => { event.preventDefault(); void submit(); }}><h2>{payment?.status === "REJECTED" ? "Resubmit Payment" : "Submit payment proof"}</h2><p>Provide a UTR / Transaction ID OR a payment screenshot. At least one is required; you may provide both.</p><label>UTR / Transaction ID<input maxLength={120} value={utr} onChange={(event) => setUtr(event.target.value)} /></label><p>OR</p><label>Payment Screenshot (PNG/JPEG, up to 700 KiB)<input type="file" accept="image/png,image/jpeg" disabled={busy} onChange={(event) => { setScreenshot(null); const file = event.target.files?.[0]; if (file) { setBusy(true); void readPaymentImage(file).then(setScreenshot).catch((error) => setMessage(error.message)).finally(() => setBusy(false)); } }} /></label><button disabled={busy}>{busy ? "Please wait…" : "Submit Payment for Verification"}</button></form></> : null}
    {receipt && paid ? <section className="state-panel" id="receipt"><h2>Receipt</h2><p>Receipt Number: {receipt.receipt_number}</p><p>{receipt.participant_name} · {receipt.college}</p><p>Registration No: {receipt.registration_number}</p>{receipt.events.map((event, index) => <p key={index}>{event.event_name} {event.team_name ? `· Team: ${event.team_name}` : ""} · Selected Members: {event.roster_names}</p>)}<p>Payment Method: {receipt.payment_method}</p><p>UTR: {receipt.utr || "Not supplied"}</p><p>Amount: ₹{receipt.amount_paise / 100}</p><p>Payment Date: {new Date(receipt.payment_date).toLocaleString()}</p><button onClick={() => window.print()}>Print Receipt</button></section> : null}
    {receipt && paid ? <a href="#receipt">View Receipt</a> : null}
    {message ? <p role="status">{message}</p> : null}<p><Link href={`/participant/registrations/${registrationId}`}>View Registration</Link></p>
  </main>;
}
