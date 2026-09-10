"use client";

import Link from "next/link";
import Script from "next/script";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { getParticipantProfile, type ParticipantProfile } from "@/lib/auth";
import { createPaymentOrder, getRegistration, type PaymentOrder, type Registration } from "@/lib/registrations";

declare global {
  interface Window {
    Cashfree?: (options: { mode: "sandbox" | "production" }) => {
      checkout: (options: { paymentSessionId: string; redirectTarget: "_self" }) => Promise<unknown>;
    };
  }
}

export default function RegistrationDetail() {
  const { registrationId } = useParams<{ registrationId: string }>();
  const [item, setItem] = useState<Registration | null>(null);
  const [profile, setProfile] = useState<ParticipantProfile | null>(null);
  const [paymentOrder, setPaymentOrder] = useState<PaymentOrder | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void Promise.resolve().then(async () => {
      try {
        const [registration, participantProfile] = await Promise.all([getRegistration(registrationId), getParticipantProfile()]);
        setItem(registration);
        setProfile(participantProfile);
      } catch {
        setItem(null);
      }
    });
  }, [registrationId]);

  if (!item) {
    return <main><h1>Loading registration...</h1></main>;
  }

  // The backend is authoritative. Unknown or stale responses fail closed.
  const paymentsEnabled = item.payments_enabled === true;

  async function order() {
    setBusy(true);
    setMessage("");
    try {
      const result = await createPaymentOrder(registrationId);
      setPaymentOrder(result);
      setMessage(`Payment order created for ₹${result.amount_paise / 100}.`);
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : "Payment order could not be created.");
    } finally {
      setBusy(false);
    }
  }

  async function proceed() {
    if (!paymentOrder?.payment_session_id || !window.Cashfree) {
      setMessage("Cashfree checkout is not configured yet.");
      return;
    }
    setBusy(true);
    setMessage("Opening secure payment...");
    try {
      const cashfree = window.Cashfree({ mode: process.env.NEXT_PUBLIC_CASHFREE_ENVIRONMENT === "production" ? "production" : "sandbox" });
      await cashfree.checkout({ paymentSessionId: paymentOrder.payment_session_id, redirectTarget: "_self" });
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : "Cashfree checkout could not be opened.");
      setBusy(false);
    }
  }

  return <main>
    {paymentsEnabled ? <Script src="https://sdk.cashfree.com/js/v3/cashfree.js" strategy="afterInteractive" /> : null}
    <p className="eyebrow">Registration detail</p>
    <h1>{item.participations.map((participation) => participation.event_name ?? participation.event_code ?? "Event").join(" · ")}</h1>
    <p>Registration No: {item.registration_number}</p>
    <p>Status: {item.status} · Payment: {item.payment.status}</p>
    <p>Participant: {item.participant_name ?? "Participant"}</p>
    {item.college ? <p>College: {item.college}</p> : null}
    {!paymentsEnabled ? <section className="state-panel" role="status"><h2>ONLINE PAYMENT TEMPORARILY UNAVAILABLE</h2><p>Registration is available, but online payment is temporarily closed. Please try again later.</p></section> : null}
    {paymentsEnabled && profile && !profile.contact_phone ? <section className="state-panel" role="alert"><p>Your contact number is required to continue with payment.</p><Link href="/account">Edit Profile</Link></section> : null}
    {paymentsEnabled && item.status === "DRAFT" && item.payment.status === "PENDING" && !paymentOrder && profile?.contact_phone && <button disabled={busy} onClick={() => void order()}>{busy ? "Creating payment order..." : "Create Payment Order"}</button>}
    {paymentsEnabled && paymentOrder?.payment_session_id && <section className="state-panel">
      <p>Amount due: ₹{paymentOrder.amount_paise / 100}</p>
      <button disabled={busy} onClick={() => void proceed()}>Proceed to Secure Payment</button>
    </section>}
    {message && <p className="form-note" role="status">{message}</p>}
    <section aria-labelledby="selected-events-title"><h2 id="selected-events-title">Selected events</h2><ul>{item.participations.map((participation) => <li key={participation.id}><strong>{participation.event_name ?? participation.event_code ?? "Event"}</strong> · {participation.participation_type}{participation.team_name ? ` · Team: ${participation.team_name}` : ""} · {participation.roster_count} participant{participation.roster_count === 1 ? "" : "s"}</li>)}</ul></section>
  </main>;
}
