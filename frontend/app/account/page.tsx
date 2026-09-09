"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { useAuth } from "@/components/auth-provider";
import { getParticipantProfile, updateParticipantProfile, type ParticipantProfile } from "@/lib/auth";

export default function AccountPage() {
  const router = useRouter();
  const { user, loading, error, signOut } = useAuth();
  const [profile, setProfile] = useState<ParticipantProfile | null>(null);
  const [message, setMessage] = useState("");
  const [profileError, setProfileError] = useState("");

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
    if (!loading && user?.role === "PARTICIPANT") void getParticipantProfile().then(setProfile).catch((cause) => setProfileError(cause instanceof Error ? cause.message : "Unable to load your profile."));
  }, [loading, router, user]);

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!profile) return;
    setMessage(""); setProfileError("");
    try {
      const form = new FormData(event.currentTarget);
      const updated = await updateParticipantProfile({
        full_name: String(form.get("full_name") ?? ""),
        contact_phone: String(form.get("contact_phone") ?? ""), whatsapp_number: String(form.get("whatsapp_number") ?? "") || null,
        college: String(form.get("college") ?? ""), department: String(form.get("department") ?? ""), course: String(form.get("course") ?? ""),
        student_id: String(form.get("student_id") ?? ""), year_of_study: Number(form.get("year_of_study")), semester: Number(form.get("semester")),
      });
      setProfile(updated); setMessage("Profile updated.");
    } catch (cause) { setProfileError(cause instanceof Error ? cause.message : "Profile update failed."); }
  }

  if (loading) return <main><p className="eyebrow">OBSIDIAN account</p><p>Loading your session…</p></main>;
  if (!user) return <main><p role="status">Redirecting to sign in…</p></main>;
  return <main><p className="eyebrow">OBSIDIAN account</p><h1>Welcome, {user.full_name}.</h1><p className="intro">Signed in as {user.email}.</p>{error ? <p className="form-error" role="alert">{error}</p> : null}{profileError ? <p className="form-error" role="alert">{profileError}</p> : null}{message ? <p className="form-note" role="status">{message}</p> : null}{user.role === "PARTICIPANT" && profile ? <form className="auth-form" onSubmit={saveProfile}><p className="eyebrow">Participant profile</p><label>Full name<input name="full_name" defaultValue={profile.full_name ?? user.full_name} required /></label><p className="detail-muted">Email: {profile.email ?? user.email} (email changes are not available here)</p><label>Mobile / contact number<input name="contact_phone" defaultValue={profile.contact_phone ?? ""} required /></label><label>WhatsApp number<input name="whatsapp_number" defaultValue={profile.whatsapp_number ?? ""} /></label><label>College<input name="college" defaultValue={profile.college ?? ""} required /></label><label>Department<input name="department" defaultValue={profile.department ?? ""} required /></label><label>Course / program<input name="course" defaultValue={profile.course ?? ""} required /></label><label>Student ID / register number<input name="student_id" defaultValue={profile.student_id ?? ""} required /></label><label>Year of study<input name="year_of_study" type="number" min="1" max="10" defaultValue={profile.year_of_study ?? ""} required /></label><label>Semester<input name="semester" type="number" min="1" max="12" defaultValue={profile.semester ?? ""} required /></label><button type="submit">Save profile</button></form> : null}<button type="button" onClick={() => void signOut()}>Sign out</button></main>;
}
