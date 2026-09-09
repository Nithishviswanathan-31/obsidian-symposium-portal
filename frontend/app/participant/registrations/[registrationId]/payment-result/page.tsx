"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import { useEffect, useState } from "react";

import { getRegistration, verifyPayment, type Registration } from "@/lib/registrations";

export default function PaymentResult() {
  const { registrationId } = useParams<{ registrationId: string }>();
  const [item, setItem] = useState<Registration | null>(null);
  const [message, setMessage] = useState("Verifying payment...");

  useEffect(() => {
    void Promise.resolve().then(async () => {
      try {
        await verifyPayment(registrationId);
        const registration = await getRegistration(registrationId);
        setItem(registration);
        setMessage(registration.status === "CONFIRMED" ? "Payment confirmed" : "Payment is still pending");
      } catch (cause) {
        setMessage(cause instanceof Error ? cause.message : "Payment verification failed.");
      }
    });
  }, [registrationId]);

  return <main>
    <p className="eyebrow">Payment result</p>
    <h1>{message}</h1>
    {item && <section className="state-panel"><h2>{item.participations.map((participation) => participation.event_name ?? participation.event_code ?? "Event").join(" · ")}</h2><p>Payment verification: {message}</p><p>Amount: ₹{item.payment.amount_paise / 100}</p><p>Registration No: {item.registration_number}</p><Link href={`/participant/registrations/${registrationId}`}>View registration</Link></section>}
  </main>;
}
