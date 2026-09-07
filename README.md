# OBSIDIAN

Fresh Symposium Registration & Event Management Portal. **Phase 1: Firestore foundation only.**

Next.js / React / TypeScript on Netlify → FastAPI → Firebase Admin SDK → Cloud Firestore.
Firestore is the only operational database; local access requires a loopback emulator
and an explicit demo project. No previous implementation or archive is reused.

## IMPLEMENTED

- Firebase Admin client, production ADC configuration and strict emulator safety.
- Central collection names, typed documents and generic bounded repositories.
- Document-ID cursors, batch get/write, native transactions and create-if-absent.
- Process liveness and separate Firestore readiness with sanitized responses.
- Deny-all browser rules, reviewed index plan and unit/API/emulator foundation tests.
- Minimal Next.js launch notice retained from Phase 0.

## NOT IMPLEMENTED

Authentication, registration, payments, judging, results, certificates, notifications,
attendance, Admin workflows and complete frontend features. No production documents,
credentials, deployment or release ZIP. Phase 2 has not started.

Read [development](docs/development.md), [architecture](docs/architecture.md),
[Firestore schema](docs/firestore-schema.md) and [testing](docs/testing.md).

Run the structural check from the root:

    python scripts/check_foundation.py

The project-local environment is .local/phase0-venv (name retained, dependencies updated
for Phase 1). Pre-existing .venv, work, database and infra artifacts remain unused.

GET /health/live reports process liveness; GET /health/ready reports Firestore
configuration and reachability. Phase 2 also provides backend-owned authentication,
users, participants, roles, sessions, reset and a minimal login/register/protected
frontend foundation. Event business services remain absent; this is not launch-ready.
