# Emulator integration tests — implemented, explicit opt-in required

Run `scripts/test_emulator.ps1` from PowerShell. It starts the official emulator with
a new `demo-obsidian-test-<8 hex>` project and passes the same project to the tests.
Missing explicit test host/project skips these tests with a BLOCKED reason. Explicit
but invalid/unreachable configuration fails. Cleanup deletes only the exact IDs each
test created, after checking emulator mode and exact-project confirmation. No wipe API.

Tests exercise the real Admin SDK, pagination, batch atomicity, create-if-absent races,
transaction concurrency/rollback and anonymous REST access denial. No business data
is seeded and no production Firebase project is contacted.
