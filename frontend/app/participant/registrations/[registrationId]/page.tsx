"use client";

import Script from "next/script";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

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
  const [paymentOrder, setPaymentOrder] = useState<PaymentOrder | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void Promise.resolve().then(async () => {
      try {
        setItem(await getRegistration(registrationId));
      } catch {
        setItem(null);
      }
    });
  }, [registrationId]);

  if (!item) {
    return <main><h1>Loading registration...</h1></main>;
  }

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
    <Script src="https://sdk.cashfree.com/js/v3/cashfree.js" strategy="afterInteractive" />
    <p className="eyebrow">Registration detail</p>
    <h1>{item.registration_number}</h1>
    <p>Status: {item.status}</p>
    <p>Payment: {item.payment.status} · ₹{item.payment.amount_paise / 100}</p>
    {item.status === "DRAFT" && item.payment.status === "PENDING" && !paymentOrder && <button disabled={busy} onClick={() => void order()}>{busy ? "Creating payment order..." : "Create Payment Order"}</button>}
    {paymentOrder?.payment_session_id && <section className="state-panel">
      <p>Amount due: ₹{paymentOrder.amount_paise / 100}</p>
      <button disabled={busy} onClick={() => void proceed()}>Proceed to Secure Payment</button>
    </section>}
    {message && <p className="form-note" role="status">{message}</p>}
    <ul>{item.participations.map((participation) => <li key={participation.id}>{participation.event_id} · {participation.participation_type}{participation.team_id ? ` · team ${participation.team_id}` : ""}</li>)}</ul>
  </main>;
}
