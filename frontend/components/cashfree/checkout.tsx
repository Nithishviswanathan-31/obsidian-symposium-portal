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

const maintenanceMessage = "Registration is available, but online payment is temporarily closed. Please try again later.";

export default function RegistrationPayment() {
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
    if (!paymentsEnabled) {
      setMessage(maintenanceMessage);
      return;
    }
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
    if (!paymentsEnabled) {
      setMessage(maintenanceMessage);
      return;
    }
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

  const eventName = item.participations.map((participation) => participation.event_name ?? participation.event_code ?? "Event").join(" · ");

  return <main>
    {paymentsEnabled ? <Script src="https://sdk.cashfree.com/js/v3/cashfree.js" strategy="afterInteractive" /> : null}
    <p className="eyebrow">Participant / Registration / Payment</p>
    <h1>Payment</h1>
    <section className="state-panel">
      <p>Registration: {eventName}</p>
      <p>Registration No: {item.registration_number}</p>
      <p>Amount Due: ₹{item.payment.amount_paise / 100}</p>
    </section>
    {!paymentsEnabled ? <section className="state-panel" role="status"><h2>ONLINE PAYMENT TEMPORARILY UNAVAILABLE</h2><p>{maintenanceMessage}</p></section> : null}
    {paymentsEnabled && profile && !profile.contact_phone ? <section className="state-panel" role="alert"><p>Your contact number is required to continue with payment.</p><Link href="/account">Edit Profile</Link></section> : null}
    {paymentsEnabled && item.status === "DRAFT" && item.payment.status === "PENDING" && !paymentOrder && profile?.contact_phone ? <button disabled={busy} onClick={() => void order()}>{busy ? "Creating payment order..." : "Create Payment Order"}</button> : null}
    {paymentsEnabled && paymentOrder?.payment_session_id ? <section className="state-panel"><p>Amount Due: ₹{paymentOrder.amount_paise / 100}</p><button disabled={busy} onClick={() => void proceed()}>Proceed to Secure Payment</button></section> : null}
    {message ? <p className="form-note" role="status">{message}</p> : null}
    <Link href={`/participant/registrations/${registrationId}`}>Back to Registration</Link>
  </main>;
}
