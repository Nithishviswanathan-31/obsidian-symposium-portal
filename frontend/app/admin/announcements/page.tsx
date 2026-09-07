"use client";

import { useState, type FormEvent } from "react";

import { sendAnnouncement } from "@/lib/admin";

export default function AdminAnnouncements() {
  const [message, setMessage] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    try { await sendAnnouncement(String(form.get("title") ?? ""), String(form.get("message") ?? "")); setMessage("Announcement saved."); event.currentTarget.reset(); }
    catch (cause) { setMessage(cause instanceof Error ? cause.message : "Unable to save announcement."); }
  }
  return <main><p className="eyebrow">Admin / Announcements</p><h1>Announcements</h1><form className="auth-form" onSubmit={submit}><label>Title<input name="title" required /></label><label>Message<textarea name="message" required /></label><button type="submit">Save</button></form>{message ? <p className="form-note" role="status">{message}</p> : null}</main>;
}

