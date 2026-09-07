"use client";

import { useEffect, useState } from "react";

import { auditLogs } from "@/lib/admin";

export default function AuditLogs() {
  const [items, setItems] = useState<{ action: string; entity_type: string; entity_id: string }[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { auditLogs().then(setItems).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load audit history.")); }, []);
  return <main><p className="eyebrow">Admin / Audit logs</p><h1>Audit history</h1>{error ? <p className="form-error" role="alert">{error}</p> : null}{!items.length && !error ? <p>No audit records yet.</p> : null}<ul>{items.map((item, index) => <li key={item.entity_id + "-" + index}>{item.action} · {item.entity_type} · {item.entity_id}</li>)}</ul></main>;
}

