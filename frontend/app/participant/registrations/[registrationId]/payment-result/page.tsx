"use client";

import { useParams } from "next/navigation";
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
    {item && <p>Registration {item.registration_number} · {item.payment.status}</p>}
  </main>;
}
