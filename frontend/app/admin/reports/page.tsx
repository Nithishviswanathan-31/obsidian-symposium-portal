"use client";

import { useState } from "react";

import { reportUrl } from "@/lib/admin";

export default function Reports() {
  const [kind, setKind] = useState("registrations");
  const [format, setFormat] = useState("csv");
  const [error, setError] = useState("");
  const [downloading, setDownloading] = useState(false);

  async function download() {
    setError("");
    setDownloading(true);
    try {
      const response = await fetch(reportUrl(kind, format), { credentials: "include" });
      if (!response.ok) throw new Error(response.status === 403 ? "Admin access required." : "Report unavailable.");
      const blob = await response.blob();
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = `${kind}.${format}`;
      link.click();
      URL.revokeObjectURL(link.href);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Report unavailable.");
    } finally {
      setDownloading(false);
    }
  }

  return <main><p className="eyebrow">Admin / Reports</p><h1>Reports</h1><label>Type<select value={kind} onChange={(event) => setKind(event.target.value)}><option>registrations</option><option>participants</option><option>teams</option><option>payments</option><option>attendance</option><option>judges</option><option>results</option><option>certificates</option><option>final</option></select></label><label>Format<select value={format} onChange={(event) => setFormat(event.target.value)}><option>csv</option><option>xlsx</option><option>pdf</option></select></label><button type="button" disabled={downloading} onClick={() => void download()}>{downloading ? "Preparing report…" : "Download report"}</button>{error ? <p className="form-error" role="alert">{error}</p> : null}</main>;
}
