# OBSIDIAN

Fresh Symposium Registration & Event Management Portal. **Phase 0: foundation only.**

Next.js, TypeScript and React on Netlify → FastAPI → Firebase Admin SDK → Cloud Firestore.
Firestore will be the only operational database; local development will use the Firestore Emulator.
No previous implementation, archive, data, dependencies, or migrations are reused.

## Current scope

- Minimal Next.js application and FastAPI process-liveness endpoint.
- Deny-all browser Firestore rules, emulator configuration and proposed query indexes.
- Schema, architecture, environment templates and test strategy.
- No database client, authentication, registration, payment, judging or other business services.
- No production event catalogue, seed data, credentials, deployment or provider integration.

## Start here

Read [development](docs/development.md) for setup and checks,
[architecture](docs/architecture.md) for boundaries,
[Firestore schema](docs/firestore-schema.md) for collections and transactions,
and [testing](docs/testing.md) for future acceptance criteria.

```text
backend/app/    FastAPI composition, configuration and layer boundaries
backend/tests/  Unit, repository, emulator, API and authorization test structure
frontend/      Next.js App Router application
tests/         Cross-project foundation checks
docs/          Design and development documentation
scripts/       Safe local verification
```

Run the dependency-free structural check from the repository root:

```powershell
python scripts/check_foundation.py
```

`GET /health/live` reports process liveness only. It does not report database readiness.
The frontend states that registration is not open and contains no invented events.

The existing workspace directories and generated artifacts were left untouched. Commands
in this project use a newly created environment under `.local/`; never activate or import
the pre-existing `.venv`, `work`, `database`, or `infra` directories.

Phase 1 has not started. This foundation is not a launch-ready portal.
