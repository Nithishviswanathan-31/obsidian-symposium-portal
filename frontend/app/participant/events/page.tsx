"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { listEvents, type EventItem } from "@/lib/events";
import { createRegistration, listMyTeams, type Team } from "@/lib/registrations";

type Selection = { event_code: string; participation_type: "INDIVIDUAL" | "TEAM"; team_id?: string; roster_participant_ids?: string[] };

export default function ParticipantEventsPage() {
  const [events, setEvents] = useState<EventItem[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [selected, setSelected] = useState<Record<string, Selection>>({});
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    Promise.all([listEvents(), listMyTeams()])
      .then(([loadedEvents, loadedTeams]) => { setEvents(loadedEvents); setTeams(loadedTeams); setState("ready"); })
      .catch((error) => { setMessage(error instanceof Error ? error.message : "Unable to load the event catalogue."); setState("error"); });
  }, []);

  function toggle(event: EventItem) {
    setSelected((current) => {
      const next = { ...current };
      if (next[event.code]) delete next[event.code];
      else next[event.code] = event.capability === "TEAM" ? { event_code: event.code, participation_type: "TEAM" } : { event_code: event.code, participation_type: "INDIVIDUAL" };
      return next;
    });
  }

  async function submit() {
    setMessage("");
    const selections = Object.values(selected);
    if (!selections.length) return;
    if (selections.some((selection) => selection.participation_type === "TEAM" && !selection.team_id)) {
      setMessage("Select a team for each team event before continuing.");
      return;
    }
    setSaving(true);
    try {
      await createRegistration(selections);
      setMessage("Registration draft created. Payment is still pending.");
      setSelected({});
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Registration could not be created.");
    } finally {
      setSaving(false);
    }
  }

  if (state === "loading") return <main><p className="eyebrow">Participant / Events</p><p role="status">Loading the live event catalogue…</p></main>;
  if (state === "error") return <main><p className="eyebrow">Participant / Events</p><p className="form-error" role="alert">{message}</p></main>;

  return <main>
    <p className="eyebrow">Participant / Events</p>
    <h1>Choose events</h1>
    {message ? <p className="form-note" role="status">{message}</p> : null}
    <div className="event-grid">
      {events.map((event) => {
        const selection = selected[event.code];
        return <article className="event-card" key={event.id}>
          <label>
            <input type="checkbox" checked={Boolean(selection)} onChange={() => toggle(event)} />
            <span className="eyebrow">{event.code}</span>
            <h2>{event.name}</h2>
            <p>{event.capability === "TEAM" ? "Team entry" : "Individual entry"} · ₹{event.fee_paise / 100}</p>
          </label>
          {selection?.participation_type === "TEAM" ? <label>Team<select value={selection.team_id ?? ""} onChange={(change) => {
            const team = teams.find((candidate) => candidate.id === change.target.value);
            setSelected((current) => ({ ...current, [event.code]: { ...selection, team_id: change.target.value || undefined, roster_participant_ids: team?.members.filter((member) => member.active).map((member) => member.participant_id) } }));
          }}>
            <option value="">Select a team</option>
            {teams.map((team) => <option value={team.id} key={team.id}>{team.name}</option>)}
          </select></label> : null}
          {selection?.participation_type === "TEAM" && selection.team_id && (() => {
            const team = teams.find((candidate) => candidate.id === selection.team_id);
            if (!team) return null;
            const roster = selection.roster_participant_ids ?? team.members.filter((member) => member.active).map((member) => member.participant_id);
            return <fieldset><legend>Event roster ({roster.length} selected)</legend>{team.members.filter((member) => member.active).map((member) => <label key={member.participant_id}><input type="checkbox" checked={roster.includes(member.participant_id)} onChange={(change) => setSelected((current) => ({ ...current, [event.code]: { ...selection, roster_participant_ids: change.target.checked ? [...roster, member.participant_id] : roster.filter((id) => id !== member.participant_id) } }))} />{member.display_name ?? member.participant_id}</label>)}</fieldset>;
          })()}
          <Link href={`/participant/events/${event.code}`}>View event</Link>
        </article>;
      })}
    </div>
    {!events.length ? <p className="form-note">No public events are available.</p> : null}
    <button disabled={saving || !Object.keys(selected).length} onClick={() => void submit()}>{saving ? "Creating draft…" : "Create registration draft"}</button>
    {events.some((event) => event.capability === "TEAM") && !teams.length ? <p className="form-note">Team events require a team. <Link href="/participant/teams">Create a team first.</Link></p> : null}
  </main>;
}
