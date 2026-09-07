"use client";

import { useState } from "react";

import { publishCertificate } from "@/lib/admin";

export default function AdminCertificates() {
  const [id, setId] = useState("");
  const [message, setMessage] = useState("");
  async function publish() {
    try { await publishCertificate(id); setMessage("Certificate published."); }
    catch (cause) { setMessage(cause instanceof Error ? cause.message : "Unable to publish certificate."); }
  }
  return <main><p className="eyebrow">Admin / Certificates</p><h1>Certificate management</h1><label>Certificate ID<input value={id} onChange={(event) => setId(event.target.value)} required /></label><button type="button" disabled={!id} onClick={() => void publish()}>Publish</button>{message ? <p className="form-note" role="status">{message}</p> : null}</main>;
}

