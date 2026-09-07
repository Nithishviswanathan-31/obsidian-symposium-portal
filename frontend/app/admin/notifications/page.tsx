"use client";

import { useState, type FormEvent } from "react";

import { sendNotification } from "@/lib/admin";

export default function AdminNotifications() {
  const [message, setMessage] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const recipients = String(form.get("recipients") ?? "").split(",").map((value) => value.trim()).filter(Boolean);
    try { await sendNotification(String(form.get("title") ?? ""), String(form.get("message") ?? ""), recipients); setMessage("Notification sent."); formElement.reset(); }
    catch (cause) { setMessage(cause instanceof Error ? cause.message : "Unable to send notification."); }
  }
  return <main><p className="eyebrow">Admin / Notifications</p><h1>Send notification</h1><form className="auth-form" onSubmit={submit}><label>Title<input name="title" required /></label><label>Message<textarea name="message" required /></label><label>Recipient user IDs<input name="recipients" required /></label><button type="submit">Send</button></form>{message ? <p className="form-note" role="status">{message}</p> : null}</main>;
}
