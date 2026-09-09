"use client";

import { useEffect, useState } from "react";

import { myResults, type Result } from "@/lib/results";

export default function Results() {
  const [items, setItems] = useState<Result[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    myResults().then(setItems).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load results."));
  }, []);

  return (
    <main>
      <p className="eyebrow">Participant / Results</p>
      <h1>Results</h1>
      {error ? <p className="form-error" role="alert">{error}</p> : null}
      {!items.length && !error ? <p>Published results will appear here.</p> : null}
      <ul>{items.map((result) => <li key={result.id}><strong>{result.event_name ?? result.event_code ?? "Event"}</strong>{result.team_name ? ` · Team: ${result.team_name}` : ""} · rank {result.rank} · score {result.score}</li>)}</ul>
    </main>
  );
}
