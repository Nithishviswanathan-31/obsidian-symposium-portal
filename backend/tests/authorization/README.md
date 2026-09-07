# Authorization tests — planned

Before business endpoints ship, cover PUBLIC, PARTICIPANT, JUDGE and ADMIN;
missing/expired/revoked tokens; wrong owner; unassigned event; participant-scoped
judge assignment; and every Admin action. See `docs/testing.md`.
Phase 1 adds access-context/policy interfaces only. Authentication and authorization
policy enforcement remain NOT IMPLEMENTED; no fake authorization is supplied.
