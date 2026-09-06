# Emulator integration tests — planned

Use a per-run `demo-obsidian-test-<random>` project ID and loopback emulator host.
Before any write or cleanup, refuse a missing emulator host or non-demo project ID.
Cleanup must be limited to the exact test project; never target production.
No destructive cleanup helper or database client is implemented in Phase 0.

See `docs/testing.md` for concurrency, payment, judging and security scenarios.
Tests will use Firebase Admin SDK for API persistence and unauthenticated Firestore
requests to verify deny-all browser rules. Admin SDK tests alone cannot test rules.
