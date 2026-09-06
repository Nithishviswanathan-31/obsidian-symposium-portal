# Local development

## Prerequisites

- Python 3.12–3.14 (3.12+ baseline).
- Node.js 24 LTS and npm; the frontend declares Node 24.
- Java 21+ and Firebase CLI for the emulator (not required for Phase 0 smoke checks).

The framework/tooling guidance is based on [Next.js installation](https://nextjs.org/docs/app/getting-started/installation)
and [Firebase emulator setup](https://firebase.google.com/docs/emulator-suite/connect_firestore).
Only declared foundation dependencies are needed. No database, authentication,
payment provider or Firebase browser SDK dependencies are installed for the app.

## Fresh environments (PowerShell)

All commands start in `D:\OBSIDIAN`. Do not use pre-existing environments or archives.

```powershell
New-Item -ItemType Directory -Force .local/tmp | Out-Null
$env:TEMP = 'D:\OBSIDIAN\.local\tmp'
$env:TMP = $env:TEMP
python -m venv .local/phase0-venv
.local/phase0-venv/Scripts/python -m pip install --cache-dir .cache/pip -r backend/requirements.lock.txt
.local/phase0-venv/Scripts/python -m pip install --cache-dir .cache/pip --no-deps -e ./backend
if (-not (Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
if (-not (Test-Path frontend/.env.local)) { Copy-Item frontend/.env.example frontend/.env.local }
```

Copy environment examples only if the destination does not already exist; never
overwrite real configuration. No real `.env` files or secrets are created by Phase 0.
Backend direct dependency ranges are in `backend/pyproject.toml`.
`backend/requirements.lock.txt` records the tested dependency resolution, including
test tools; install it before the editable package to reproduce that resolution.
This freeze is from Python 3.14 on Windows and is not a cross-platform hashed lock.
Review upgrades and rerun checks on the selected production host before release.

Start FastAPI in one terminal:

```powershell
.local/phase0-venv/Scripts/python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

Start Next.js in another:

```powershell
Set-Location D:\OBSIDIAN\frontend
$env:NEXT_TELEMETRY_DISABLED = '1'
npm.cmd ci --cache D:\OBSIDIAN\.cache\npm
npm.cmd run dev
```

Use `npm install` for the first resolution if a lockfile is unavailable. Commit the
fresh lockfile, never copy a lockfile or node_modules from a previous implementation.
Visit `http://localhost:3000` and `http://127.0.0.1:8000/health/live`.
Interactive API docs are available at `/docs` outside production. The only application
endpoint is liveness. No event catalogue, auth or payment API exists yet.

## Environment variables

| Variable | Location | Phase 0 / future behavior |
| --- | --- | --- |
| `APP_ENV` | backend | Consumed: development/test/production; production disables API docs |
| `CORS_ORIGINS` | backend | Consumed: JSON array of explicit frontend origins; default empty, no wildcard |
| `NEXT_PUBLIC_API_BASE_URL` | frontend | Reserved public API origin; no HTTP client yet |
| `FIREBASE_PROJECT_ID` | backend | Reserved; `demo-obsidian` locally, explicit real ID later in production |
| `FIRESTORE_EMULATOR_HOST` | backend | Reserved; `127.0.0.1:8080`, no URL scheme; must be absent in production |
| `GOOGLE_APPLICATION_CREDENTIALS` | backend only | Reserved optional server-side credential file; prefer workload identity/ADC |
| `JWT_SIGNING_KEY`, `JWT_ISSUER`, `JWT_AUDIENCE` | backend only | Reserved; unset until secure authentication is implemented |
| `PAYMENT_PROVIDER`, `PAYMENT_PROVIDER_KEY_ID`, `PAYMENT_PROVIDER_KEY_SECRET`, `PAYMENT_WEBHOOK_SECRET` | backend only | Reserved; unset until a real adapter is configured and tested |

Backend resolves `.env` relative to `backend/` regardless of launch directory. Next.js
loads `frontend/.env.local`. The root `.env.example` is a reference, not a shared
configuration loader. `NEXT_PUBLIC_*` values are public build-time values; never put
secrets there. Fee is a future server invariant, never an environment variable.

## Firestore Emulator

Once Firebase CLI is available, run from the repository root:

```powershell
firebase emulators:start --only firestore --project demo-obsidian
```

Use a demo project ID explicitly on every local command. No login or production
credentials are required for the demo emulator. Firestore binds to loopback port 8080
and emulator UI to loopback port 4000. No import, export, data seed or old project
restore is part of setup. Emulator data is ephemeral by default.

The future Admin SDK adapter will consume project ID and emulator host. Starting the
emulator today does not connect the Phase 0 backend. A failed emulator connection
must fail closed once implemented. The rules deny direct browser access; Admin SDK
access is not governed by those client rules. Integration tests must use an isolated
`demo-obsidian-test-<random>` project, never clear the developer or production project.

Firebase CLI/Java installation and emulator launch are optional infrastructure setup,
not completed or required business integration in this phase. Before production,
validate index deployment in an isolated staging Firestore project: the emulator does
not enforce all production composite-index requirements.

## Checks

```powershell
Set-Location D:\OBSIDIAN
python scripts/check_foundation.py
.local/phase0-venv/Scripts/python -m pytest backend/tests -c backend/pyproject.toml
Set-Location frontend
npm.cmd run lint
npm.cmd run typecheck
$env:NEXT_TELEMETRY_DISABLED = '1'
npm.cmd run build
```

The standard-library structural suite requires no installation. The backend suite
covers the implemented liveness/configuration surface only. Repository, emulator and
authorization suites are documented directories, not passing placeholder tests.
No business or end-to-end coverage is claimed. See [testing strategy](testing.md).
The frontend typecheck generates Next.js route types first, so it also works before
the first build on a clean checkout.

Known tooling limitations: ESLint is pinned to 9.39.5 because the React/import/a11y
plugins bundled by the selected Next.js config do not support ESLint 10. npm reports
that ESLint 9 is deprecated; review this development-tool pin when the plugins update.
The current Starlette test client also emits upstream httpx/AnyIO deprecation warnings.
These do not imply authentication, database integration or business coverage.

## Deployment preparation

The root `netlify.toml` sets base `frontend`, build `npm run build` and publish `.next`.
Netlify provides its Next.js adapter. Set the public API URL in Netlify after a
separate FastAPI host exists. Deploy FastAPI using a Python-capable HTTPS runtime,
appropriate worker configuration and least-privilege Firestore IAM. Do not place
FastAPI or Admin credentials in the frontend build. Database rules/index deployment,
production credentials, JWT keys, provider setup and domain/cookie policy are future
release work. No deployment has been attempted in Phase 0.

## Workspace safety

Never delete the repository root or recursively remove project source. No source
cleanup is part of this foundation. If generated artifacts eventually need removal,
resolve and verify the exact absolute path lies inside `D:\OBSIDIAN` and belongs to
the intended generated directory first. Do not inspect, import or build from excluded
pre-existing artifacts. Use only the new manifests and documented entry points.
