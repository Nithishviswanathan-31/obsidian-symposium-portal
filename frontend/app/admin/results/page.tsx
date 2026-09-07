"use client";

import { useState } from "react";

import { adminResultAction } from "@/lib/admin";

export default function AdminResults() {
  const [eventId, setEventId] = useState("");
  const [message, setMessage] = useState("");
  async function act(action: "aggregate" | "finalize" | "publish") {
    try { await adminResultAction(eventId, action); setMessage(action + " completed."); }
    catch (cause) { setMessage(cause instanceof Error ? cause.message : action + " failed."); }
  }
  return <main><p className="eyebrow">Admin / Results</p><h1>Result management</h1><label>Event ID<input value={eventId} onChange={(event) => setEventId(event.target.value)} required /></label><p><button type="button" disabled={!eventId} onClick={() => void act("aggregate")}>Aggregate</button>{" "}<button type="button" disabled={!eventId} onClick={() => void act("finalize")}>Finalize</button>{" "}<button type="button" disabled={!eventId} onClick={() => void act("publish")}>Publish</button></p>{message ? <p className="form-note" role="status">{message}</p> : null}</main>;
}

