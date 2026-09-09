"use client";

import { FormEvent, useEffect, useState } from "react";

import {
  createOnSpotParticipant,
  createOnSpotRegistration,
  onSpotTeams,
  searchOnSpotParticipants,
  type OnSpotParticipant,
  type OnSpotRegistration,
  type OnSpotTeam,
} from "@/lib/admin";
import { adminEvents, type EventItem } from "@/lib/events";

type ParticipantDraft = {
  email: string;
  full_name: string;
  password: string;
  contact_phone: string;
  whatsapp_number: string;
  college: string;
  department: string;
  course: string;
  student_id: string;
  year_of_study: string;
  semester: string;
};

const emptyParticipant: ParticipantDraft = {
  email: "",
  full_name: "",
  password: "",
  contact_phone: "",
  whatsapp_number: "",
  college: "",
  department: "",
  course: "",
  student_id: "",
  year_of_study: "",
  semester: "",
};

export default function AdminOnSpotPage() {
  const [events, setEvents] = useState<EventItem[]>([]);
  const [participantQuery, setParticipantQuery] = useState("");
  const [participants, setParticipants] = useState<OnSpotParticipant[]>([]);
  const [selectedParticipant, setSelectedParticipant] = useState<OnSpotParticipant | null>(null);
  const [participantDraft, setParticipantDraft] = useState<ParticipantDraft>(emptyParticipant);
  const [teams, setTeams] = useState<OnSpotTeam[]>([]);
  const [eventCode, setEventCode] = useState("");
  const [teamId, setTeamId] = useState("");
  const [result, setResult] = useState<OnSpotRegistration | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);
  const [creatingParticipant, setCreatingParticipant] = useState(false);
  const [registering, setRegistering] = useState(false);

  const selectedEvent = events.find((event) => event.code === eventCode) ?? null;
  const isTeamEvent = selectedEvent?.capability === "TEAM";

  useEffect(() => {
    void adminEvents().then(setEvents).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load events."))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedParticipant || !isTeamEvent) return;
    let active = true;
    void onSpotTeams(selectedParticipant.user_id)
      .then((nextTeams) => {
        if (active) setTeams(nextTeams);
      })
      .catch((cause) => {
        if (active) setError(cause instanceof Error ? cause.message : "Unable to load participant teams.");
      });
    return () => {
      active = false;
    };
  }, [isTeamEvent, selectedParticipant]);

  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setMessage("");
    if (participantQuery.trim().length < 2) {
      setError("Enter at least two characters to search.");
      return;
    }
    setSearching(true);
    try {
      setParticipants(await searchOnSpotParticipants(participantQuery));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Participant search failed.");
    } finally {
      setSearching(false);
    }
  }

  async function createParticipant(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setMessage("");
    setCreatingParticipant(true);
    try {
      const created = await createOnSpotParticipant({
        email: participantDraft.email,
        full_name: participantDraft.full_name,
        password: participantDraft.password,
        contact_phone: participantDraft.contact_phone,
        whatsapp_number: participantDraft.whatsapp_number,
        college: participantDraft.college,
        department: participantDraft.department,
        course: participantDraft.course,
        student_id: participantDraft.student_id,
        year_of_study: participantDraft.year_of_study ? Number(participantDraft.year_of_study) : null,
        semester: participantDraft.semester ? Number(participantDraft.semester) : null,
      });
      setSelectedParticipant(created);
      setTeamId("");
      setParticipants([created]);
      setParticipantDraft(emptyParticipant);
      setMessage("Participant created and selected for registration.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Participant could not be created.");
    } finally {
      setCreatingParticipant(false);
    }
  }

  async function registerParticipant(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setMessage("");
    setResult(null);
    if (!selectedParticipant || !selectedEvent) {
      setError("Select a participant and event first.");
      return;
    }
    if (isTeamEvent && !teamId) {
      setError("Select a team for this event.");
      return;
    }
    setRegistering(true);
    try {
      const registration = await createOnSpotRegistration({
        participant_id: selectedParticipant.user_id,
        selected_events: [{ event_code: selectedEvent.code, participation_type: isTeamEvent ? "TEAM" : "INDIVIDUAL", team_id: isTeamEvent ? teamId : null }],
        payment_method: "MANUAL",
      });
      setResult(registration);
      setMessage("On-spot registration confirmed with manual payment.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "On-spot registration failed.");
    } finally {
      setRegistering(false);
    }
  }

  return (
    <main>
      <p className="eyebrow">Admin / On-Spot Registration</p>
      <h1>On-spot registration</h1>
      <p className="intro">Register an existing participant at the event desk using the server-authoritative event fee and manual payment path.</p>
      {error ? <p className="form-error" role="alert">{error}</p> : null}
      {message ? <p className="form-note" role="status">{message}</p> : null}

      <section className="auth-card" aria-labelledby="search-participant-title">
        <p className="eyebrow">Step 1</p>
        <h2 id="search-participant-title">Search existing participant</h2>
        <form className="auth-form" onSubmit={search}>
          <label>Participant name, email, phone or registration number<input value={participantQuery} onChange={(event) => setParticipantQuery(event.target.value)} required /></label>
          <button type="submit" disabled={searching}>{searching ? "Searching…" : "Search participant"}</button>
        </form>
        {participants.length ? <ul className="selection-list">{participants.map((participant) => <li key={participant.user_id}><button className={selectedParticipant?.user_id === participant.user_id ? "selection-item selected" : "selection-item"} type="button" onClick={() => { setSelectedParticipant(participant); setTeamId(""); }}><strong>{participant.full_name}</strong><span>{participant.email}{participant.contact_phone ? ` · ${participant.contact_phone}` : ""}</span></button></li>)}</ul> : null}
        {selectedParticipant ? <p role="status">Selected: {selectedParticipant.full_name} · {selectedParticipant.email}</p> : null}
      </section>

      <section className="auth-card" aria-labelledby="create-participant-title">
        <p className="eyebrow">Step 2</p>
        <h2 id="create-participant-title">Create new participant</h2>
        <p className="detail-muted">The participant login password is accepted only through the secure server-side account flow and is never displayed after submission.</p>
        <form className="auth-form" onSubmit={createParticipant}>
          <label>Full name<input value={participantDraft.full_name} onChange={(event) => setParticipantDraft({ ...participantDraft, full_name: event.target.value })} required /></label>
          <label>Email<input type="email" value={participantDraft.email} onChange={(event) => setParticipantDraft({ ...participantDraft, email: event.target.value })} required /></label>
          <label>Participant login password<input type="password" minLength={8} autoComplete="new-password" value={participantDraft.password} onChange={(event) => setParticipantDraft({ ...participantDraft, password: event.target.value })} required /></label>
          <label>Phone<input value={participantDraft.contact_phone} onChange={(event) => setParticipantDraft({ ...participantDraft, contact_phone: event.target.value })} /></label>
          <label>WhatsApp<input value={participantDraft.whatsapp_number} onChange={(event) => setParticipantDraft({ ...participantDraft, whatsapp_number: event.target.value })} /></label>
          <label>College<input value={participantDraft.college} onChange={(event) => setParticipantDraft({ ...participantDraft, college: event.target.value })} /></label>
          <label>Department<input value={participantDraft.department} onChange={(event) => setParticipantDraft({ ...participantDraft, department: event.target.value })} /></label>
          <label>Course<input value={participantDraft.course} onChange={(event) => setParticipantDraft({ ...participantDraft, course: event.target.value })} /></label>
          <label>Student ID / register number<input value={participantDraft.student_id} onChange={(event) => setParticipantDraft({ ...participantDraft, student_id: event.target.value })} /></label>
          <label>Year of study<input type="number" min={1} max={10} value={participantDraft.year_of_study} onChange={(event) => setParticipantDraft({ ...participantDraft, year_of_study: event.target.value })} /></label>
          <label>Semester<input type="number" min={1} max={12} value={participantDraft.semester} onChange={(event) => setParticipantDraft({ ...participantDraft, semester: event.target.value })} /></label>
          <button type="submit" disabled={creatingParticipant}>{creatingParticipant ? "Creating…" : "Create and select participant"}</button>
        </form>
      </section>

      <section className="auth-card" aria-labelledby="registration-title">
        <p className="eyebrow">Steps 3–6</p>
        <h2 id="registration-title">Select event and confirm</h2>
        {loading ? <p role="status">Loading event catalogue…</p> : null}
        <form className="auth-form" onSubmit={registerParticipant}>
          <label>Event<select value={eventCode} onChange={(event) => { setEventCode(event.target.value); setTeamId(""); }} required><option value="">Select event</option>{events.map((event) => <option key={event.id} value={event.code}>{event.code} · {event.name} ({event.capability})</option>)}</select></label>
          {isTeamEvent ? <label>Team<select value={teamId} onChange={(event) => setTeamId(event.target.value)} required><option value="">Select team</option>{teams.filter((team) => team.active).map((team) => <option key={team.id} value={team.id}>{team.name} ({team.members.filter((member) => member.active).length} members)</option>)}</select></label> : null}
          <label>Payment method<select value="MANUAL" disabled><option value="MANUAL">Manual payment at desk</option></select></label>
          <p className="detail-muted">The backend calculates the amount from the selected event. Online Cashfree checkout is not used for Admin on-spot registration; this flow records the desk payment through the existing manual-payment path.</p>
          <button type="submit" disabled={registering || !selectedParticipant || !selectedEvent}>{registering ? "Confirming…" : "Confirm registration"}</button>
        </form>
      </section>

      {result ? <section className="auth-card" aria-labelledby="receipt-title"><p className="eyebrow">Step 7</p><h2 id="receipt-title">Registration receipt</h2><dl className="detail-list"><div><dt>Registration number</dt><dd>{result.receipt.registration_number}</dd></div><div><dt>Participant</dt><dd>{result.receipt.participant_name}</dd></div><div><dt>Event</dt><dd>{result.receipt.event_names.join(", ")}</dd></div>{result.receipt.team_names.length ? <div><dt>Team</dt><dd>{result.receipt.team_names.join(", ")}</dd></div> : null}<div><dt>Selected participants</dt><dd>{result.receipt.selected_member_count}</dd></div><div><dt>Amount</dt><dd>₹{result.receipt.amount_paise / 100}</dd></div><div><dt>Payment status</dt><dd>{result.receipt.payment_status}</dd></div><div><dt>Registration status</dt><dd>{result.registration.status}</dd></div></dl></section> : null}
    </main>
  );
}
