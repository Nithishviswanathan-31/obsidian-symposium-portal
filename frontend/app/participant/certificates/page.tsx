"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { createCertificate, myCertificates, myResults } from "@/lib/results";

type Certificate = { id: string; certificate_identifier: string; event_id: string; result_id: string | null; status: string; is_published: boolean };
type Result = { id: string; event_id: string; rank: number; status: string };

export default function Certificates() {
  const [items, setItems] = useState<Certificate[]>([]);
  const [results, setResults] = useState<Result[]>([]);
  const [error, setError] = useState("");

  async function load() {
    try {
      const [certificates, publishedResults] = await Promise.all([myCertificates(), myResults()]);
      setItems(certificates);
      setResults(publishedResults);
    } catch {
      setError("Unable to load certificates.");
    }
  }

  useEffect(() => {
    let active = true;
    Promise.all([myCertificates(), myResults()])
      .then(([certificates, publishedResults]) => {
        if (!active) return;
        setItems(certificates);
        setResults(publishedResults);
      })
      .catch(() => {
        if (active) setError("Unable to load certificates.");
      });
    return () => { active = false; };
  }, []);

  async function issue(resultId: string) {
    setError("");
    try {
      await createCertificate(resultId);
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to create certificate.");
    }
  }

  const certificateResultIds = new Set(items.map((item) => item.result_id).filter(Boolean));

  return (
    <main>
      <p className="eyebrow">Participant / Certificates</p>
      <h1>Certificates</h1>
      {error ? <p className="form-error" role="alert">{error}</p> : null}
      {items.length === 0 && results.length === 0 && !error ? <p>No certificates available.</p> : null}
      {results.length > 0 ? (
        <section aria-labelledby="eligible-title">
          <h2 id="eligible-title">Published results</h2>
          <ul>
            {results.map((result) => (
              <li key={result.id}>
                {result.event_id} · rank {result.rank} · {certificateResultIds.has(result.id) ? "Certificate requested" : <button type="button" onClick={() => void issue(result.id)}>Create certificate</button>}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      {items.length > 0 ? (
        <section aria-labelledby="certificate-list-title">
          <h2 id="certificate-list-title">Issued certificates</h2>
          <ul>{items.map((certificate) => <li key={certificate.id}><Link href={`/participant/certificates/${certificate.id}`}>{certificate.certificate_identifier}</Link> · {certificate.status}</li>)}</ul>
        </section>
      ) : null}
    </main>
  );
}
