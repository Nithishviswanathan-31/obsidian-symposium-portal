import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

function load(relative, dependencies, globals = {}) {
  const code = ts.transpileModule(readFileSync(new URL(relative, import.meta.url), "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  const exports = {};
  vm.runInNewContext(code, { exports, require: (name) => dependencies[name], ...globals });
  return exports;
}
function client(fetch) {
  const api = load("../lib/api.ts", {}, { process: { env: {} }, AbortController, setTimeout, clearTimeout, fetch });
  return load("../lib/admin.ts", { "@/lib/api": api });
}

test("team draft quote and confirmation preserve identity, leader and explicit roster without separate account creation", async () => {
  const calls = [];
  const api = client(async (path, init) => {
    calls.push({ path, init });
    return { ok: true, json: async () => path.endsWith("/quote") ? { amount_paise: 47400 } : { receipt: { source: "ON_SPOT" } } };
  });
  const draft = { selected_events: [{ event_code: "ROBOTICS", participation_type: "TEAM" }], payment_method: "MANUAL",
    new_team: { name: "Tech Titans", leader_key: "existing", roster_keys: ["existing", "new"], members: [
      { key: "existing", participant_id: "rahul" },
      { key: "new", new_participant: { full_name: "Vijay", email: "vijay@example.com", password: "fixture-password", college: "Another College" } },
      { key: "reserve", participant_id: "arun" },
    ] } };
  const quote = await api.quoteOnSpotRegistration(draft);
  assert.equal(quote.amount_paise, 47400);
  await api.createOnSpotRegistration({ ...draft, quoted_amount_paise: quote.amount_paise });
  assert.deepEqual(calls.map((call) => call.path), ["/api/v1/admin/on-spot/registrations/quote", "/api/v1/admin/on-spot/registrations"]);
  assert.deepEqual(JSON.parse(calls[0].init.body), draft);
  assert.deepEqual(JSON.parse(calls[1].init.body), { ...draft, quoted_amount_paise: 47400 });
  for (const call of calls) { assert.equal(call.init.method, "POST"); assert.equal(call.init.credentials, "include"); }
});

test("existing team transmits the leader and selected subset; individual request remains compatible", async () => {
  const calls = [];
  const api = client(async (path, init) => { calls.push(JSON.parse(init.body)); return { ok: true, json: async () => ({}) }; });
  const team = { participant_id: "leader", selected_events: [{ event_code: "TEAM-EVENT", participation_type: "TEAM", team_id: "team", roster_participant_ids: ["leader", "member"] }], payment_method: "MANUAL" };
  const individual = { participant_id: "person", selected_events: [{ event_code: "SOLO", participation_type: "INDIVIDUAL" }], payment_method: "MANUAL" };
  await api.createOnSpotRegistration(team); await api.createOnSpotRegistration(individual);
  assert.deepEqual(calls, [team, individual]);
});

test("review conflicts retain the operator-facing backend message", async () => {
  const api = client(async () => ({ ok: false, status: 409, json: async () => ({ detail: "Rahul is already registered for this event." }) }));
  await assert.rejects(api.quoteOnSpotRegistration({}), /Rahul is already registered/);
});
