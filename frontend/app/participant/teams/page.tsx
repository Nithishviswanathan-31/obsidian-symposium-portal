"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import {
  acceptTeamInvitation,
  createTeam,
  deactivateTeam,
  leaveTeam,
  listMyTeams,
  listTeamInvitations,
  removeTeamMember,
  rejectTeamInvitation,
  searchTeamParticipants,
  sendTeamInvitation,
  updateTeam,
  type Team,
  type TeamInvitation,
  type TeamParticipant,
} from "@/lib/registrations";

export default function MyTeams() {
  const [teams, setTeams] = useState<Team[]>([]);
  const [invitations, setInvitations] = useState<TeamInvitation[]>([]);
  const [name, setName] = useState("");
  const [editingTeamId, setEditingTeamId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [manageTeamId, setManageTeamId] = useState<string | null>(null);
  const [inviteTeamId, setInviteTeamId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [matches, setMatches] = useState<TeamParticipant[]>([]);
  const [selected, setSelected] = useState<TeamParticipant | null>(null);
  const [searching, setSearching] = useState(false);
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

  useEffect(() => {
    const term = query.trim();
    let active = true;
    const timer = window.setTimeout(() => {
      if (!inviteTeamId || term.length < 2) {
        if (active) { setMatches([]); setSearching(false); }
        return;
      }
      setSearching(true);
      void searchTeamParticipants(term, inviteTeamId)
        .then((items) => { if (active) setMatches(items); })
        .catch((cause) => { if (active) setError(cause instanceof Error ? cause.message : "Participants could not be found."); })
        .finally(() => { if (active) setSearching(false); });
    }, 350);
    return () => { active = false; window.clearTimeout(timer); };
  }, [inviteTeamId, query]);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setMessage(""); setBusy(true);
    try { await createTeam(name); setName(""); setMessage("Team created."); await load(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Team could not be created."); }
    finally { setBusy(false); }
  }

  async function saveTeam(event: FormEvent<HTMLFormElement>, teamId: string) {
    event.preventDefault(); setError(""); setMessage(""); setBusy(true);
    try { await updateTeam(teamId, editName); setEditingTeamId(null); setEditName(""); setMessage("Team name updated."); await load(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Team could not be updated."); }
    finally { setBusy(false); }
  }

  async function deactivate(team: Team) {
    if (!window.confirm("Deactivate this team? Existing registration/history records will be preserved.")) return;
    setError(""); setMessage(""); setBusy(true);
    try { await deactivateTeam(team.id); setMessage(`${team.name} was deactivated.`); await load(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Team could not be deactivated."); }
    finally { setBusy(false); }
  }

  async function leave(team: Team) {
    if (!window.confirm(`Leave ${team.name}?`)) return;
    setError(""); setMessage(""); setBusy(true);
    try { await leaveTeam(team.id); setMessage(`You left ${team.name}.`); await load(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "You could not leave the team."); }
    finally { setBusy(false); }
  }

  async function remove(team: Team, participantId: string, displayName: string | null) {
    if (!window.confirm(`Remove ${displayName ?? "this member"} from ${team.name}?`)) return;
    setError(""); setMessage(""); setBusy(true);
    try { await removeTeamMember(team.id, participantId); setMessage("Team member removed."); await load(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Team member could not be removed."); }
    finally { setBusy(false); }
  }

  function openInvite(teamId: string) {
    setInviteTeamId(inviteTeamId === teamId ? null : teamId);
    setQuery(""); setMatches([]); setSelected(null); setError("");
  }

  async function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!inviteTeamId || !selected?.can_invite) return;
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
      <label>Team name<input value={name} onChange={(event) => setName(event.target.value)} required maxLength={120} /></label>
      <button disabled={busy}>{busy ? "Working…" : "Create team"}</button>
    </form>
    {message ? <p className="form-note" role="status">{message}</p> : null}
    {error ? <p className="form-error" role="alert">{error}</p> : null}

    <section>
      <p className="eyebrow">My team</p>
      {teams.length === 0 ? <p className="form-note">You are not in an active team yet.</p> : teams.map((team) => <article className="state-panel" key={team.id}>
        {editingTeamId === team.id ? <form className="auth-form" onSubmit={(event) => void saveTeam(event, team.id)}>
          <label>Team name<input value={editName} onChange={(event) => setEditName(event.target.value)} required maxLength={120} /></label>
          <button disabled={busy}>Save team</button>
          <button className="button button-quiet" type="button" onClick={() => setEditingTeamId(null)}>Cancel</button>
        </form> : <>
          <h2>{team.name}</h2>
          <p>Status: Active</p>
          <p>Team leader: {team.owner_name ?? "Team leader"}</p>
          <p>Member count: {team.members.filter((member) => member.active).length}</p>
        </>}
        <section aria-labelledby={`members-${team.id}`}>
          <h3 id={`members-${team.id}`}>Current members</h3>
          <ul className="selection-list">
            {team.members.filter((member) => member.active).map((member) => <li key={member.participant_id} className="state-panel">
              <strong>{member.display_name ?? "Participant"}{member.participant_id === team.owner_user_id ? " · Team leader" : ""}</strong>
              {member.email ? <p>{member.email}</p> : null}
              {member.college ? <p>{member.college}{member.department ? ` · ${member.department}` : ""}{member.course ? ` · ${member.course}` : ""}</p> : null}
              {member.student_id ? <p>Student ID: {member.student_id}</p> : null}
              {team.is_owner && member.participant_id !== team.owner_user_id && manageTeamId === team.id ? <button className="button button-quiet" type="button" disabled={busy} onClick={() => void remove(team, member.participant_id, member.display_name)}>Remove member</button> : null}
            </li>)}
          </ul>
        </section>
        {team.is_owner ? <div className="button-row">
          <button className="button button-quiet" type="button" onClick={() => { setEditingTeamId(team.id); setEditName(team.name); setError(""); }}>Edit Team</button>
          <button className="button button-quiet" type="button" onClick={() => setManageTeamId(manageTeamId === team.id ? null : team.id)}>Manage Members</button>
          <button className="button button-quiet" type="button" onClick={() => openInvite(team.id)}>{inviteTeamId === team.id ? "Close Invite Form" : "Invite Member"}</button>
          <button className="button button-quiet" type="button" disabled={busy} onClick={() => void deactivate(team)}>Deactivate Team</button>
        </div> : <button className="button button-quiet" type="button" disabled={busy} onClick={() => void leave(team)}>Leave Team</button>}
        {inviteTeamId === team.id ? <form className="auth-form" onSubmit={invite}>
          <label>Search Participant<input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Name, email, mobile, college, or student ID" minLength={2} /></label>
          {query.trim().length > 0 && query.trim().length < 2 ? <p className="detail-muted">Enter at least 2 characters.</p> : null}
          {searching ? <p className="detail-muted" role="status">Searching participants…</p> : null}
          {!searching && query.trim().length >= 2 && !matches.length ? <p className="detail-muted">No matching participants.</p> : null}
          {query.trim().length >= 2 && matches.length > 0 ? <ul className="selection-list">{matches.map((match) => <li key={match.participant_id} className="state-panel">
            <strong>{match.full_name}</strong>
            {match.college ? <p>{match.college}{match.department ? ` · ${match.department}` : ""}{match.course ? ` · ${match.course}` : ""}</p> : null}
            {match.student_id ? <p>Student ID: {match.student_id}</p> : null}
            <p>{match.email}{match.contact_phone ? ` · ${match.contact_phone}` : ""}</p>
            <button className="button button-quiet" type="button" disabled={!match.can_invite || busy} onClick={() => setSelected(match)}>{match.invite_state === "AVAILABLE" ? (selected?.participant_id === match.participant_id ? "Selected" : "Invite") : match.invite_state === "ALREADY_MEMBER" ? "Already a team member" : "Already in another active team"}</button>
          </li>)}</ul> : null}
          <button disabled={busy || !selected?.can_invite} type="submit">Send Invitation</button>
        </form> : null}
      </article>)}
    </section>

    <section>
      <p className="eyebrow">Pending team invitations</p>
      {invitations.length === 0 ? <p className="form-note">No pending invitations.</p> : <ul className="selection-list">{invitations.map((invitation) => <li className="state-panel" key={invitation.id}><strong>{invitation.team_name}</strong><p>Invited by {invitation.inviter_name}</p><button className="button button-primary" type="button" disabled={busy} onClick={() => void respond(invitation, true)}>Accept</button><button className="button button-quiet" type="button" disabled={busy} onClick={() => void respond(invitation, false)}>Reject</button></li>)}</ul>}
    </section>
  </main>;
}
