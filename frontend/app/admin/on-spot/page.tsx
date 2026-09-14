"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import {
  createOnSpotParticipant, createOnSpotRegistration, quoteOnSpotRegistration,
  onSpotTeams, searchOnSpotParticipants,
  type OnSpotParticipant, type OnSpotParticipantInput, type OnSpotRegistration,
  type OnSpotRegistrationInput, type OnSpotTeam,
} from "@/lib/admin";
import { adminEvents, type EventItem } from "@/lib/events";

type Member = { key: string; existing?: OnSpotParticipant; draft?: OnSpotParticipantInput };
const memberName = (member: Member) => member.existing?.full_name ?? member.draft?.full_name ?? "Participant";
const memberEmail = (member: Member) => member.existing?.email ?? member.draft?.email ?? "";
const memberCollege = (member: Member) => member.existing?.college ?? member.draft?.college;
const emailIdentity = (email: string) => email.trim().toLowerCase();
const money = (paise: number) => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(paise / 100);

function ParticipantForm({ initial, onSave, onCancel, saving, draftMode }: {
  initial?: OnSpotParticipantInput; onSave: (input: OnSpotParticipantInput) => void;
  onCancel: () => void; saving: boolean; draftMode: boolean;
}) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const optional = (name: string) => String(data.get(name) ?? "").trim() || null;
    const number = (name: string) => optional(name) ? Number(data.get(name)) : null;
    onSave({ full_name: String(data.get("full_name") ?? "").trim(), email: String(data.get("email") ?? "").trim(),
      password: String(data.get("password") ?? ""), contact_phone: optional("contact_phone"),
      whatsapp_number: optional("whatsapp_number"), college: optional("college"), department: optional("department"),
      course: optional("course"), student_id: optional("student_id"), year_of_study: number("year_of_study"), semester: number("semester") });
  }
  return <form className="auth-form" onSubmit={submit}>
    <h3>{initial ? "Edit pending participant" : "Create new participant"}</h3>
    <p className="detail-muted">{draftMode ? "This account will be created only when registration is confirmed." : "Create and select a participant for individual registration."}</p>
    <label>Full name<input name="full_name" defaultValue={initial?.full_name} required maxLength={160} pattern={".*\\S.*"} /></label>
    <label>Email<input name="email" type="email" defaultValue={initial?.email} required /></label>
    <label>Participant login password<input name="password" type="password" defaultValue={initial?.password} autoComplete="new-password" minLength={8} maxLength={128} required /></label>
    <label>Phone<input name="contact_phone" defaultValue={initial?.contact_phone ?? ""} maxLength={40} /></label>
    <label>WhatsApp<input name="whatsapp_number" defaultValue={initial?.whatsapp_number ?? ""} maxLength={40} /></label>
    <label>College<input name="college" defaultValue={initial?.college ?? ""} maxLength={160} /></label>
    <label>Department<input name="department" defaultValue={initial?.department ?? ""} maxLength={160} /></label>
    <label>Course<input name="course" defaultValue={initial?.course ?? ""} maxLength={160} /></label>
    <label>Student ID / register number<input name="student_id" defaultValue={initial?.student_id ?? ""} maxLength={80} /></label>
    <label>Year of study<input name="year_of_study" type="number" min={1} max={10} defaultValue={initial?.year_of_study ?? ""} /></label>
    <label>Semester<input name="semester" type="number" min={1} max={12} defaultValue={initial?.semester ?? ""} /></label>
    <div className="button-row"><button disabled={saving}>{saving ? "Saving..." : draftMode ? "Save pending participant" : "Create and select participant"}</button>
      <button className="button button-quiet" type="button" onClick={onCancel} disabled={saving}>Cancel</button></div>
  </form>;
}

export default function AdminOnSpotPage() {
  const [events, setEvents] = useState<EventItem[]>([]);
  const [eventCode, setEventCode] = useState("");
  const [mode, setMode] = useState<"existing" | "new">("existing");
  const [participant, setParticipant] = useState<OnSpotParticipant | null>(null);
  const [query, setQuery] = useState("");
  const [matches, setMatches] = useState<OnSpotParticipant[]>([]);
  const [searched, setSearched] = useState(false);
  const [teams, setTeams] = useState<OnSpotTeam[]>([]);
  const [teamId, setTeamId] = useState("");
  const [teamName, setTeamName] = useState("");
  const [members, setMembers] = useState<Member[]>([]);
  const [leaderKey, setLeaderKey] = useState("");
  const [rosterKeys, setRosterKeys] = useState<string[]>([]);
  const [existingRoster, setExistingRoster] = useState<string[]>([]);
  const [editor, setEditor] = useState<"search" | "create" | null>(null);
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [review, setReview] = useState<{ payload: OnSpotRegistrationInput; amount: number } | null>(null);
  const [result, setResult] = useState<OnSpotRegistration | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);
  const [loadingTeams, setLoadingTeams] = useState(false);
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);
  const selectedEvent = events.find((item) => item.code === eventCode);
  const isTeam = selectedEvent?.capability === "TEAM";
  const isNewTeam = isTeam && mode === "new";
  const selectedTeam = teams.find((team) => team.id === teamId);
  const count = isNewTeam ? rosterKeys.length : existingRoster.length;
  const minimum = selectedEvent?.min_team_size;
  const maximum = selectedEvent?.max_team_size;
  const invalidSize = isTeam && (minimum == null || maximum == null || count < minimum || count > maximum);
  const locked = busy || review !== null || result !== null;

  useEffect(() => {
    void adminEvents().then(setEvents).catch((cause) => setError(cause instanceof Error ? cause.message : "Unable to load events."))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!participant || !isTeam || mode !== "existing") return;
    let active = true;
    void onSpotTeams(participant.user_id).then((items) => { if (active) setTeams(items); })
      .catch((cause) => { if (active) setError(cause instanceof Error ? cause.message : "Unable to load teams."); })
      .finally(() => { if (active) setLoadingTeams(false); });
    return () => { active = false; };
  }, [participant, isTeam, mode, eventCode]);

  function resetSelection() {
    setTeamId(""); setTeams([]); setExistingRoster([]); setReview(null);
  }
  function openEditor(next: "search" | "create") {
    setEditor(next); setEditingKey(null); setMatches([]); setSearched(false); setQuery("");
  }
  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setSearching(true);
    try { setMatches(await searchOnSpotParticipants(query.trim())); setSearched(true); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Participant search failed."); }
    finally { setSearching(false); }
  }
  function addExisting(item: OnSpotParticipant) {
    if (isNewTeam) {
      if (members.some((member) => member.existing?.user_id === item.user_id || emailIdentity(memberEmail(member)) === emailIdentity(item.email))) {
        setError("This participant is already in the team draft."); return;
      }
      const key = crypto.randomUUID();
      setMembers((current) => [...current, { key, existing: item }]);
      if (!leaderKey) { setLeaderKey(key); setRosterKeys((current) => [...current, key]); }
      else if (maximum != null && rosterKeys.length < maximum) setRosterKeys((current) => [...current, key]);
    } else {
      setParticipant(item); resetSelection(); setLoadingTeams(Boolean(isTeam));
    }
    setEditor(null); setMatches([]); setMessage(isNewTeam ? "Participant added to team draft." : "Participant selected.");
  }
  async function saveParticipant(input: OnSpotParticipantInput) {
    if (!input.full_name.trim()) { setError("Full name is required."); return; }
    if (isNewTeam) {
      if (members.some((member) => member.key !== editingKey && emailIdentity(memberEmail(member)) === emailIdentity(input.email))) {
        setError("This email is already in the team draft."); return;
      }
      const key = editingKey ?? crypto.randomUUID();
      setMembers((current) => editingKey ? current.map((member) => member.key === editingKey ? { key, draft: input } : member) : [...current, { key, draft: input }]);
      if (!editingKey) {
        if (!leaderKey) { setLeaderKey(key); setRosterKeys((current) => [...current, key]); }
        else if (maximum != null && rosterKeys.length < maximum) setRosterKeys((current) => [...current, key]);
      }
      setEditor(null); setEditingKey(null); setMessage("Pending participant saved. No account has been created yet.");
      return;
    }
    if (submitting.current) return;
    submitting.current = true; setBusy(true); setError("");
    try {
      const created = await createOnSpotParticipant({ ...input, contact_phone: input.contact_phone ?? "", whatsapp_number: input.whatsapp_number ?? "",
        college: input.college ?? "", department: input.department ?? "", course: input.course ?? "", student_id: input.student_id ?? "" });
      setParticipant(created); setEditor(null); setMessage("Participant created and selected.");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Participant could not be created."); }
    finally { submitting.current = false; setBusy(false); }
  }
  function removeMember(key: string) {
    const remaining = members.filter((member) => member.key !== key);
    setMembers(remaining); setRosterKeys((current) => current.filter((value) => value !== key));
    if (leaderKey === key) setLeaderKey("");
    if (editingKey === key) { setEditor(null); setEditingKey(null); }
  }
  function selectLeader(key: string) {
    setLeaderKey(key);
    if (key && !rosterKeys.includes(key)) setRosterKeys((current) => [...current, key]);
  }
  function buildPayload(): OnSpotRegistrationInput {
    if (!selectedEvent) throw new Error("Select an event.");
    const selection = { event_code: selectedEvent.code, participation_type: selectedEvent.capability };
    if (!isTeam) {
      if (!participant) throw new Error("Select or create a participant.");
      return { participant_id: participant.user_id, selected_events: [selection], payment_method: "MANUAL" };
    }
    if (invalidSize) throw new Error(`Select ${minimum}-${maximum} members for this event.`);
    if (isNewTeam) {
      if (!teamName.trim() || teamName.trim().length > 120) throw new Error("Enter a team name of 1-120 characters.");
      if (!leaderKey || !rosterKeys.includes(leaderKey)) throw new Error("Select a team leader and include them in the event roster.");
      return { selected_events: [selection], payment_method: "MANUAL", new_team: {
        name: teamName.trim(), leader_key: leaderKey, roster_keys: rosterKeys,
        members: members.map((member) => member.existing ? { key: member.key, participant_id: member.existing.user_id } : { key: member.key, new_participant: member.draft! }),
      } };
    }
    if (!selectedTeam || !participant || selectedTeam.owner_user_id !== participant.user_id || !existingRoster.includes(participant.user_id)) {
      throw new Error("Select the team leader, their team, and a roster including the leader.");
    }
    return { participant_id: participant.user_id, selected_events: [{ ...selection, team_id: selectedTeam.id, roster_participant_ids: existingRoster }], payment_method: "MANUAL" };
  }
  async function continueRegistration() {
    if (submitting.current) return;
    submitting.current = true; setBusy(true); setError(""); setMessage("");
    try {
      const payload = buildPayload();
      if (isTeam) {
        const quote = await quoteOnSpotRegistration(payload);
        setReview({ payload, amount: quote.amount_paise }); setEditor(null);
      } else {
        setResult(await createOnSpotRegistration(payload));
      }
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Registration could not be completed. Check registration history before retrying."); }
    finally { submitting.current = false; setBusy(false); }
  }
  async function confirmTeam() {
    if (!review || submitting.current) return;
    submitting.current = true; setBusy(true); setError("");
    try {
      const response = await createOnSpotRegistration({ ...review.payload, quoted_amount_paise: review.amount });
      setResult(response); setReview(null); setMembers([]); setEditor(null); setEditingKey(null);
      setMessage("On-spot team registration confirmed with manual desk payment.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Registration could not be completed. Check registration history before retrying.");
      setReview(null);
    } finally { submitting.current = false; setBusy(false); }
  }
  function startAnother() {
    setResult(null); setReview(null); setMembers([]); setRosterKeys([]); setLeaderKey(""); setTeamName("");
    setParticipant(null); setMatches([]); setEditor(null); setMessage(""); setError(""); resetSelection();
  }

  return <main>
    <p className="eyebrow">Admin / On-Spot Registration</p><h1>On-spot registration</h1>
    <p className="intro">Register participants and teams at the event desk. Fees are calculated by the server.</p>
    {error ? <p className="form-error" role="alert">{error}</p> : null}
    {message ? <p className="form-note" role="status">{message}</p> : null}
    <fieldset disabled={locked}>
      <legend>Registration details</legend>
      <section className="auth-card">
        <h2>Select event</h2>
        {loading ? <p role="status">Loading events...</p> : null}
        <label>Event<select value={eventCode} onChange={(event) => {
          const next = events.find((item) => item.code === event.target.value);
          setEventCode(event.target.value); resetSelection(); setEditor(null);
          setLoadingTeams(Boolean(participant && next?.capability === "TEAM" && mode === "existing"));
        }}><option value="">Select event</option>{events.filter((item) => item.is_active && item.is_published && item.registration_open && item.status === "OPEN").map((item) => <option key={item.id} value={item.code}>{item.name} ({item.capability})</option>)}</select></label>
        {isTeam ? <label>Team registration<select value={mode} onChange={(event) => { setMode(event.target.value as "existing" | "new"); resetSelection(); setEditor(null); setLoadingTeams(Boolean(participant && event.target.value === "existing")); }}><option value="existing">Use Existing Team</option><option value="new">Create New Team</option></select></label> : null}
      </section>
      {selectedEvent ? <section className="auth-card">
        <h2>{isNewTeam ? "New team" : isTeam ? "Select team leader" : "Select participant"}</h2>
        {isNewTeam ? <label>Team name<input value={teamName} maxLength={120} onChange={(event) => setTeamName(event.target.value)} required /></label> : <>
          {isTeam ? <p className="detail-muted">Search for the participant who leads the team. Only teams they own can be selected.</p> : null}
          {participant ? <p>Selected: <strong>{participant.full_name}</strong> | {participant.email}{participant.college ? ` | ${participant.college}` : ""}</p> : null}
        </>}
        <div className="button-row">
          <button className="button button-quiet" type="button" onClick={() => openEditor("search")}>{isNewTeam ? "+ Add Existing Participant" : isTeam ? "Search team leader" : "Search existing participant"}</button>
          {!isTeam || isNewTeam ? <button className="button button-quiet" type="button" onClick={() => openEditor("create")}>+ Create New Participant</button> : null}
        </div>
        {editor === "search" ? <form className="auth-form" onSubmit={search}>
          <label>Name, email, phone or application registration number<input value={query} minLength={2} maxLength={120} required onChange={(event) => setQuery(event.target.value)} /></label>
          <button type="submit" disabled={searching}>{searching ? "Searching..." : "Search"}</button>
          {searched && !matches.length ? <p role="status">No matching participants found.</p> : null}
          {matches.length ? <ul className="selection-list">{matches.map((item) => <li key={item.user_id}><button className="selection-item" type="button" onClick={() => addExisting(item)} disabled={isNewTeam && members.some((member) => member.existing?.user_id === item.user_id || emailIdentity(memberEmail(member)) === emailIdentity(item.email))}><strong>{item.full_name}</strong><span>{item.email}{item.contact_phone ? ` | ${item.contact_phone}` : ""}{item.college ? ` | ${item.college}` : ""}</span></button></li>)}</ul> : null}
        </form> : null}
        {editor === "create" ? <ParticipantForm key={editingKey ?? "new"} initial={members.find((member) => member.key === editingKey)?.draft} draftMode={Boolean(isNewTeam)} saving={busy} onSave={(input) => void saveParticipant(input)} onCancel={() => { setEditor(null); setEditingKey(null); }} /> : null}
        {isNewTeam ? <>
          <label>Team leader<select value={leaderKey} onChange={(event) => selectLeader(event.target.value)}><option value="">Select leader</option>{members.map((member) => <option key={member.key} value={member.key}>{memberName(member)}</option>)}</select></label>
          <h3>Team members and event roster</h3>
          <p className="detail-muted">Check the members participating in this event. Unchecked members still join the reusable team. The leader must participate.</p>
          <ul className="selection-list">{members.map((member) => <li className="state-panel" key={member.key}>
            <label><input type="checkbox" checked={rosterKeys.includes(member.key)} disabled={member.key === leaderKey} onChange={(event) => setRosterKeys((current) => event.target.checked ? [...current, member.key] : current.filter((key) => key !== member.key))} />{memberName(member)} {member.key === leaderKey ? "| Leader" : ""}</label>
            <p>{member.existing ? "Existing" : "New | Pending creation"} | {memberEmail(member)}{memberCollege(member) ? ` | ${memberCollege(member)}` : ""}</p>
            {member.draft ? <button className="button button-quiet" type="button" onClick={() => { setEditingKey(member.key); setEditor("create"); }}>Edit {memberName(member)}</button> : null}
            <button className="button button-quiet" type="button" onClick={() => removeMember(member.key)}>Remove {memberName(member)}</button>
          </li>)}</ul>
        </> : isTeam && participant ? <>
          {loadingTeams ? <p role="status">Loading leader teams...</p> : !teams.length ? <p role="status">No active teams owned by this participant. Select their team leader or create a new team.</p> : null}
          <label>Existing team<select value={teamId} onChange={(event) => { setTeamId(event.target.value); const team = teams.find((item) => item.id === event.target.value); setExistingRoster(team ? [team.owner_user_id] : []); }}><option value="">Select team</option>{teams.map((team) => <option key={team.id} value={team.id}>{team.name} ({team.members.filter((member) => member.active).length} members)</option>)}</select></label>
          {selectedTeam ? <fieldset><legend>Select event roster</legend>{selectedTeam.members.filter((member) => member.active).map((member) => <label key={member.participant_id}><input type="checkbox" checked={existingRoster.includes(member.participant_id)} disabled={member.participant_id === selectedTeam.owner_user_id} onChange={(event) => setExistingRoster((current) => event.target.checked ? [...current, member.participant_id] : current.filter((id) => id !== member.participant_id))} />{member.display_name ?? member.participant_id}{member.participant_id === selectedTeam.owner_user_id ? " | Leader" : ""}{member.college ? ` | ${member.college}` : ""}</label>)}</fieldset> : null}
        </> : null}
        {isTeam ? <p role="status" className={invalidSize ? "form-error" : "form-note"}>Event team size: {count} / {maximum}. Required: {minimum}-{maximum} members.</p> : null}
      </section> : null}
      <section className="auth-card"><h2>Payment and confirmation</h2><p>Manual payment at desk | On-Spot</p>
        <p className="detail-muted">Confirm after collecting the reviewed amount. Confirmation records the desk payment and registers the selected participants.</p>
        <button type="button" disabled={!selectedEvent || busy || loadingTeams || searching || Boolean(invalidSize) || (isNewTeam ? !leaderKey || !teamName.trim() : !participant || (isTeam && !teamId))} onClick={() => void continueRegistration()}>{busy ? "Processing..." : isTeam ? "Continue / Review" : "Confirm registration"}</button>
      </section>
    </fieldset>
    {review ? <section className="auth-card" aria-labelledby="review-title"><h2 id="review-title">Review team registration</h2>
      <dl className="detail-list"><div><dt>Event</dt><dd>{selectedEvent?.name}</dd></div><div><dt>Team</dt><dd>{isNewTeam ? teamName.trim() : selectedTeam?.name}</dd></div><div><dt>Leader / payer</dt><dd>{isNewTeam ? memberName(members.find((member) => member.key === leaderKey)!) : participant?.full_name}</dd></div><div><dt>Event team size</dt><dd>{count}</dd></div><div><dt>Amount due</dt><dd>{money(review.amount)}</dd></div><div><dt>Source / payment</dt><dd>On-Spot | Manual desk payment</dd></div></dl>
      <h3>Selected event members</h3><ul>{isNewTeam ? members.filter((member) => rosterKeys.includes(member.key)).map((member) => <li key={member.key}>{memberName(member)} | {member.existing ? "Existing" : "New"}{memberCollege(member) ? ` | ${memberCollege(member)}` : ""}</li>) : selectedTeam?.members.filter((member) => existingRoster.includes(member.participant_id)).map((member) => <li key={member.participant_id}>{member.display_name}{member.college ? ` | ${member.college}` : ""}</li>)}</ul>
      {isNewTeam && members.length > count ? <p>{members.length - count} other member(s) will join the team without registration for this event.</p> : null}
      <p className="detail-muted">The server checks the roster and fee again at confirmation. A fee change requires another review.</p>
      <div className="button-row"><button type="button" disabled={busy} onClick={() => void confirmTeam()}>{busy ? "Confirming..." : "Confirm registration and desk payment"}</button><button className="button button-quiet" type="button" disabled={busy} onClick={() => setReview(null)}>Edit registration</button></div>
    </section> : null}
    {result ? <section className="auth-card" aria-labelledby="receipt-title"><h2 id="receipt-title">Registration receipt</h2>
      <dl className="detail-list"><div><dt>Registration number</dt><dd>{result.receipt.registration_number}</dd></div><div><dt>Participant / leader</dt><dd>{result.receipt.participant_name}</dd></div><div><dt>Event</dt><dd>{result.receipt.event_names.join(", ")}</dd></div>{result.receipt.team_names.length ? <div><dt>Team</dt><dd>{result.receipt.team_names.join(", ")}</dd></div> : null}<div><dt>Selected participants</dt><dd>{result.receipt.selected_member_count}</dd></div><div><dt>Amount</dt><dd>{money(result.receipt.amount_paise)}</dd></div><div><dt>Payment status</dt><dd>{result.receipt.payment_status} | Manual desk payment</dd></div><div><dt>Registration status</dt><dd>{result.registration.status}</dd></div><div><dt>Source</dt><dd>On-Spot</dd></div></dl>
      {result.registration.participations.map((part) => <p key={part.id}>{part.event_name}: {part.roster_names.join(", ")}</p>)}
      <button type="button" onClick={startAnother}>Start another registration</button>
    </section> : null}
  </main>;
}
