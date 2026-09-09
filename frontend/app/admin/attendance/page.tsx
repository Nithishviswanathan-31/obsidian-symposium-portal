"use client";

import { useEffect, useState } from "react";

import { adminAttendance, type AttendanceRecord, updateAttendance } from "@/lib/admin";

export default function AdminAttendance() {
  const [items, setItems] = useState<AttendanceRecord[]>([]);
  const [participationId, setParticipationId] = useState("");
  const [error, setError] = useState("");
  const load = () => adminAttendance().then(setItems).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load attendance."));
  useEffect(() => { void load(); }, []);
  async function act(action: "check-in" | "check-out") { setError(""); try { await updateAttendance(action, participationId); await load(); } catch (cause) { setError(cause instanceof Error ? cause.message : "Attendance update failed."); } }
  return <main><p className="eyebrow">Admin / Attendance</p><h1>Attendance operations</h1><label>Participation ID (technical)<input value={participationId} onChange={(event) => setParticipationId(event.target.value)} required /></label><p><button type="button" disabled={!participationId} onClick={() => void act("check-in")}>Check in</button>{" "}<button type="button" disabled={!participationId} onClick={() => void act("check-out")}>Check out</button></p>{error ? <p className="form-error" role="alert">{error}</p> : null}<ul>{items.map((item) => <li key={item.id}><strong>{item.event_name ?? item.event_code ?? "Event"}</strong>{item.team_name ? ` · Team: ${item.team_name}` : ""} · {item.checked_out ? "Checked out" : item.checked_in ? "Checked in" : "Not checked in"}</li>)}</ul></main>;
}
