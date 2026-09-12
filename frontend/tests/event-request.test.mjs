import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

function load(relative, dependencies, globals = {}) {
  const source = readFileSync(new URL(relative, import.meta.url), "utf8");
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  const exports = {};
  vm.runInNewContext(code, { exports, require: (name) => dependencies[name], ...globals });
  return exports;
}

test("event editing sends credentialed PATCH and returns the updated object", async () => {
  let request;
  const updated = { id: "event-one", name: "Updated", fee_paise: 15000 };
  const api = load("../lib/api.ts", {}, {
    process: { env: {} }, AbortController, setTimeout, clearTimeout,
    fetch: async (path, init) => { request = { path, init }; return { ok: true, json: async () => updated }; },
  });
  const events = load("../lib/events.ts", { "@/lib/api": api });
  assert.equal(await events.updateAdminEvent("event-one", { name: "Updated", fee_paise: 15000 }), updated);
  assert.equal(request.path, "/api/v1/admin/events/event-one");
  assert.equal(request.init.method, "PATCH");
  assert.equal(request.init.credentials, "include");
  assert.deepEqual(JSON.parse(request.init.body), { name: "Updated", fee_paise: 15000 });
});

test("form patch omits unchanged and immutable fields and preserves explicit clearing", () => {
  class FormDataFixture {
    constructor(values) { this.values = values; }
    get(name) { return this.values[name] ?? null; }
  }
  const events = load("../lib/events.ts", {}, { FormData: FormDataFixture });
  const form = { code: "BYTE-KNIGHT", name: "Byte & Knight", short_label: "Byte", category_id: "cat", capability: "INDIVIDUAL", fee_paise: "15000", description: "Original" };
  const original = { ...events.eventFormPayload(form), id: "event-one", version: 9 };
  assert.equal(JSON.stringify(events.eventPatchPayload(form, original)), "{}");
  const patch = events.eventPatchPayload({ ...form, fee_paise: "17500", description: "" }, original);
  assert.deepEqual(JSON.parse(JSON.stringify(patch)), { fee_paise: 17500, description: null });
});
