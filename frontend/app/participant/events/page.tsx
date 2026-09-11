"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { listEvents, type EventItem } from "@/lib/events";
import { createRegistration, quoteRegistration, listMyTeams, type Team } from "@/lib/registrations";

type Selection = { event_code: string; participation_type: "INDIVIDUAL" | "TEAM"; team_id?: string; roster_participant_ids?: string[] };

export default function ParticipantEventsPage() {
  const router = useRouter();
  const [review, setReview] = useState<{ selections: Selection[]; amount_paise: number } | null>(null);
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

  function initialRoster(event: EventItem, team: Team): string[] {
    const activeMembers = team.members.filter((member) => member.active);
    if (!event.max_team_size || activeMembers.length <= event.max_team_size) return activeMembers.map((member) => member.participant_id);
    const currentMember = activeMembers.find((member) => member.is_current_user);
    const limited = activeMembers.slice(0, event.max_team_size);
    if (currentMember && !limited.some((member) => member.participant_id === currentMember.participant_id)) limited[limited.length - 1] = currentMember;
    return limited.map((member) => member.participant_id);
  }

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
    for (const selection of selections) {
      if (selection.participation_type !== "TEAM") continue;
      const event = events.find((candidate) => candidate.code === selection.event_code);
      const team = teams.find((candidate) => candidate.id === selection.team_id);
      const roster = selection.roster_participant_ids ?? [];
      if (!event || !team || roster.length < (event.min_team_size ?? 1) || roster.length > (event.max_team_size ?? roster.length)) {
        setMessage(`Choose between ${event?.min_team_size ?? 1} and ${event?.max_team_size ?? "the allowed"} active members for ${event?.name ?? "this team event"}.`);
        return;
      }
      if (!team.members.some((member) => member.active && member.is_current_user && roster.includes(member.participant_id))) {
        setMessage("Your event roster must include you.");
        return;
      }
    }
    setSaving(true);
    try {
      const quote = await quoteRegistration(selections);
      setReview({ selections, amount_paise: quote.amount_paise });
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Registration could not be created.");
    } finally {
      setSaving(false);
    }
  }

  async function register() {
    if (!review) return;
    setSaving(true);
    try {
      const registration = await createRegistration(review.selections);
      router.push(`/participant/registrations/${registration.id}/payment`);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Registration could not be created."); setSaving(false); }
  }

  if (state === "loading") return <main><p className="eyebrow">Participant / Events</p><p role="status">Loading the live event catalogue…</p></main>;
  if (state === "error") return <main><p className="eyebrow">Participant / Events</p><p className="form-error" role="alert">{message}</p></main>;

  return <main>
    <p className="eyebrow">Participant / Events</p>
    <h1>Choose events</h1>
    {message ? <p className="form-note" role="status">{message}</p> : null}
    <fieldset disabled={saving || review !== null}><legend>Event selection</legend><div className="event-grid">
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
            setSelected((current) => ({ ...current, [event.code]: { ...selection, team_id: change.target.value || undefined, roster_participant_ids: team ? initialRoster(event, team) : undefined } }));
          }}>
            <option value="">Select a team</option>
            {teams.map((team) => <option value={team.id} key={team.id}>{team.name} ({team.members.filter((member) => member.active).length} member{team.members.filter((member) => member.active).length === 1 ? "" : "s"})</option>)}
          </select></label> : null}
          {selection?.participation_type === "TEAM" && selection.team_id && (() => {
            const team = teams.find((candidate) => candidate.id === selection.team_id);
            if (!team) return null;
            const roster = selection.roster_participant_ids ?? team.members.filter((member) => member.active).map((member) => member.participant_id);
            const minimum = event.min_team_size ?? 1;
            const maximum = event.max_team_size ?? Number.MAX_SAFE_INTEGER;
            return <fieldset><legend>Selected team: {team.name} · Event roster ({roster.length} selected)</legend><p className="detail-muted">Choose {minimum}–{event.max_team_size ?? "the allowed number"} active members for this event.</p>{team.members.filter((member) => member.active).map((member) => <label key={member.participant_id}><input type="checkbox" checked={roster.includes(member.participant_id)} disabled={roster.includes(member.participant_id) ? roster.length <= minimum || member.is_current_user : roster.length >= maximum} onChange={(change) => setSelected((current) => ({ ...current, [event.code]: { ...selection, roster_participant_ids: change.target.checked ? [...roster, member.participant_id] : roster.filter((id) => id !== member.participant_id) } }))} />{member.display_name ?? "Participant"}{member.is_current_user ? " (you)" : ""}</label>)}</fieldset>;
          })()}
          <Link href={`/participant/events/${event.code}`}>View event</Link>
        </article>;
      })}
    </div></fieldset>
    {!events.length ? <p className="form-note">No public events are available.</p> : null}
    <button disabled={saving || !Object.keys(selected).length} onClick={() => void submit()}>{saving ? "Please wait…" : "Review selection"}</button>
    {review ? <section className="state-panel"><h2>Review registration</h2>{review.selections.map((selection) => <p key={selection.event_code}>{events.find((event) => event.code === selection.event_code)?.name} · {selection.participation_type}{selection.team_id ? ` · ${teams.find((team) => team.id === selection.team_id)?.name} · ${selection.roster_participant_ids?.map((id) => teams.find((team) => team.id === selection.team_id)?.members.find((member) => member.participant_id === id)?.display_name).join(", ")}` : ""}</p>)}<p>Amount due: ₹{review.amount_paise / 100}</p><button disabled={saving} onClick={() => void register()}>REGISTER</button><button disabled={saving} onClick={() => setReview(null)}>Edit selection</button></section> : null}
    {events.some((event) => event.capability === "TEAM") && !teams.length ? <p className="form-note">Team events require a team. <Link href="/participant/teams">Create a team first.</Link></p> : null}
  </main>;
}
