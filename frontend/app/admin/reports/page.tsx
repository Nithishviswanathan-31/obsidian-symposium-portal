"use client";

import { useState } from "react";

import { reportUrl } from "@/lib/admin";

const reportKinds = [
  ["registrations", "Registrations"], ["participant-list", "Participant List"], ["college-wise", "College-wise Participants"], ["event-wise", "Event-wise Participants"], ["team-list", "Team List"], ["payment-collection", "Payment Collection"], ["pending-payment", "Pending Payment"], ["on-spot", "On-Spot Registration"], ["daily-registration", "Daily Registration"], ["daily-collection", "Daily Collection"], ["participants", "Participants"], ["teams", "Teams"], ["payments", "Payments"], ["attendance", "Attendance"], ["judges", "Judges"], ["results", "Results"], ["certificates", "Certificates"], ["final", "Final Registration Report"],
] as const;

export default function Reports() {
  const [kind, setKind] = useState("registrations");
  const [format, setFormat] = useState("csv");
  const [error, setError] = useState("");
  const [downloading, setDownloading] = useState(false);
  async function download() {
    setError(""); setDownloading(true);
    try { const response = await fetch(reportUrl(kind, format), { credentials: "include" }); if (!response.ok) throw new Error(response.status === 403 ? "Admin access required." : "Report unavailable."); const blob = await response.blob(); const link = document.createElement("a"); link.href = URL.createObjectURL(blob); link.download = `${kind}.${format}`; link.click(); URL.revokeObjectURL(link.href); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Report unavailable."); }
    finally { setDownloading(false); }
  }
  return <main><p className="eyebrow">Admin / Reports</p><h1>Reports</h1><label>Report type<select value={kind} onChange={(event) => setKind(event.target.value)}>{reportKinds.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label><label>Format<select value={format} onChange={(event) => setFormat(event.target.value)}><option>csv</option><option>xlsx</option><option>pdf</option></select></label><button type="button" disabled={downloading} onClick={() => void download()}>{downloading ? "Preparing…" : "Download report"}</button>{error ? <p className="form-error" role="alert">{error}</p> : null}</main>;
}
