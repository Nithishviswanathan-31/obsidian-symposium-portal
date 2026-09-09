"use client";

import { useEffect, useState } from "react";

import { markRead, notifications, type Notice } from "@/lib/attendance";

export default function Notifications() {
  const [items, setItems] = useState<Notice[]>([]);
  const [error, setError] = useState("");
  const load = () => notifications().then(setItems).catch(() => setError("Unable to load notifications."));

  useEffect(() => { void load(); }, []);

  return (
    <main>
      <p className="eyebrow">Participant / Notifications</p>
      <h1>Notifications</h1>
      {error ? <p className="form-error" role="alert">{error}</p> : null}
      {!items.length && !error ? <p>No notifications.</p> : null}
      <ul>{items.map((item) => <li key={item.id}><strong>{item.event_name ?? item.title}</strong>{item.event_name ? ` · ${item.title}` : ""} · {item.read ? "Read" : "Unread"}{!item.read ? <button type="button" onClick={() => void markRead(item.id).then(load)}>Mark read</button> : null}<p>{item.message}</p></li>)}</ul>
    </main>
  );
}
