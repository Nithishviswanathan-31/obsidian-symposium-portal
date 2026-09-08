"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import {
  acceptTeamInvitation,
  createTeam,
  listMyTeams,
  listTeamInvitations,
  rejectTeamInvitation,
  searchTeamParticipants,
  sendTeamInvitation,
  type Team,
  type TeamInvitation,
  type TeamParticipant,
} from "@/lib/registrations";

export default function MyTeams() {
  const [teams, setTeams] = useState<Team[]>([]);
  const [invitations, setInvitations] = useState<TeamInvitation[]>([]);
  const [name, setName] = useState("");
  const [inviteTeamId, setInviteTeamId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [matches, setMatches] = useState<TeamParticipant[]>([]);
  const [selected, setSelected] = useState<TeamParticipant | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [nextTeams, nextInvitations] = await Promise.all([listMyTeams(), listTeamInvitations()]);
      setTeams(nextTeams);
      setInvitations(nextInvitations);
      setError("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Sign in to manage teams.");
    }
  }, []);

  useEffect(() => { void Promise.resolve().then(load); }, [load]);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setMessage(""); setBusy(true);
    try { await createTeam(name); setName(""); setMessage("Team created."); await load(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Team could not be created."); }
    finally { setBusy(false); }
  }

  async function search() {
    setError(""); setSelected(null);
    if (query.trim().length < 2) { setMatches([]); return; }
    try { setMatches(await searchTeamParticipants(query)); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Participants could not be found."); }
  }

  async function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!inviteTeamId || !selected) return;
    setBusy(true); setError(""); setMessage("");
    try {
      await sendTeamInvitation(inviteTeamId, selected.participant_id);
      setMessage(`Invitation sent to ${selected.full_name}.`);
      setInviteTeamId(null); setQuery(""); setMatches([]); setSelected(null);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Invitation could not be sent."); }
    finally { setBusy(false); }
  }

  async function respond(invitation: TeamInvitation, accept: boolean) {
    setBusy(true); setError(""); setMessage("");
    try {
      if (accept) await acceptTeamInvitation(invitation.id); else await rejectTeamInvitation(invitation.id);
      setMessage(accept ? `You joined ${invitation.team_name}.` : "Invitation rejected.");
      await load();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Invitation could not be updated."); }
    finally { setBusy(false); }
  }

  return <main>
    <p className="eyebrow">Participant / Teams</p>
    <h1>Teams</h1>
    <p className="form-note">Create a reusable team and invite participants before selecting it for a team event.</p>
    <form className="auth-form" onSubmit={add}>
      <label>Team name<input value={name} onChange={(event) => setName(event.target.value)} required /></label>
      <button disabled={busy}>{busy ? "Working…" : "Create team"}</button>
    </form>
    {message && <p className="form-note" role="status">{message}</p>}
    {error && <p className="form-error" role="alert">{error}</p>}

    <section>
      <p className="eyebrow">My team</p>
      {teams.length === 0 ? <p className="form-note">You are not in an active team yet.</p> : teams.map((team) => <article className="state-panel" key={team.id}>
        <h2>{team.name}</h2>
        <p>Team leader: {team.owner_name ?? team.owner_user_id}</p>
        <p>Member count: {team.members.filter((member) => member.active).length}</p>
        <ul className="selection-list">
          {team.members.filter((member) => member.active).map((member) => <li key={member.participant_id}>{member.display_name ?? member.participant_id}{member.email ? ` · ${member.email}` : ""}</li>)}
        </ul>
        {team.is_owner && <button className="button button-quiet" type="button" onClick={() => { setInviteTeamId(inviteTeamId === team.id ? null : team.id); setError(""); }}>
          {inviteTeamId === team.id ? "Close Invite Form" : "Invite Member"}
        </button>}
        {inviteTeamId === team.id && <form className="auth-form" onSubmit={invite}>
          <label>Search participant<input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Name, email, college, or student ID" minLength={2} /></label>
          <button className="button button-quiet" type="button" onClick={() => { void search(); }}>Search</button>
          {matches.length > 0 && <ul className="selection-list">{matches.map((match) => <li key={match.participant_id}><button className={`selection-item${selected?.participant_id === match.participant_id ? " selected" : ""}`} type="button" onClick={() => setSelected(match)}><strong>{match.full_name}</strong><span>{match.email}{match.college ? ` · ${match.college}` : ""}</span></button></li>)}</ul>}
          <button disabled={busy || !selected} type="submit">Send Invitation</button>
        </form>}
      </article>)}
    </section>

    <section>
      <p className="eyebrow">Pending team invitations</p>
      {invitations.length === 0 ? <p className="form-note">No pending invitations.</p> : <ul className="selection-list">{invitations.map((invitation) => <li className="state-panel" key={invitation.id}><strong>{invitation.team_name}</strong><p>Invited by {invitation.inviter_name}</p><button className="button button-primary" type="button" disabled={busy} onClick={() => void respond(invitation, true)}>Accept</button><button className="button button-quiet" type="button" disabled={busy} onClick={() => void respond(invitation, false)}>Reject</button></li>)}</ul>}
    </section>
  </main>;
}
