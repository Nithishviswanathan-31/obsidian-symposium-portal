"use client";

import { useEffect, useState } from "react";

import { attendance, type AttendanceRecord } from "@/lib/attendance";

export default function Attendance() {
  const [items, setItems] = useState<AttendanceRecord[]>([]);

  useEffect(() => { attendance().then(setItems).catch(() => setItems([])); }, []);

  return (
    <main>
      <p className="eyebrow">Participant / Attendance</p>
      <h1>Attendance</h1>
      {!items.length ? <p>No attendance records yet.</p> : null}
      <ul>{items.map((item) => <li key={item.id}><strong>{item.event_name ?? item.event_code ?? "Event"}</strong>{item.team_name ? ` · Team: ${item.team_name}` : ""} · {item.checked_out ? "Checked out" : item.checked_in ? "Checked in" : "Not checked in"}</li>)}</ul>
    </main>
  );
}
