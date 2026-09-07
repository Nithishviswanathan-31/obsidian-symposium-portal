# Development — Phase 1

## IMPLEMENTED setup

Prerequisites: Python 3.12–3.14, Node 24, and Java 21+ for the emulator. This workspace
uses Python 3.14, Node 24, and the project-local Temurin Java 21 runtime under
`work/jdk21`. Start commands from D:\OBSIDIAN.

Use .local/phase0-venv, created fresh in Phase 0 and updated for Phase 1; never activate
the pre-existing root .venv or reuse old artifacts. All tool caches below stay local.

### Python (PowerShell)

    New-Item -ItemType Directory -Force .local/tmp | Out-Null
    $env:TEMP = 'D:\OBSIDIAN\.local\tmp'
    $env:TMP = $env:TEMP
    python -m venv .local/phase0-venv
    .local/phase0-venv/Scripts/python -m pip install --cache-dir .cache/pip -r backend/requirements.lock.txt
    .local/phase0-venv/Scripts/python -m pip install --cache-dir .cache/pip --no-deps -e ./backend
    if (-not (Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }

The freeze includes Firebase Admin 7.5.0, its dependencies and test tools. It records
Python 3.14/Windows resolution, not a cross-platform hash-verified lock. Verify the
selected production platform before deployment. Example copy is an operator setup
step: this phase does not create real environment files or credentials.

### Official Firestore Emulator

    npm.cmd install --prefix .local/firebase-tools firebase-tools@15.29.0 --cache D:\OBSIDIAN\.cache\npm --no-fund --no-audit
    $env:FIREBASE_EMULATORS_PATH = 'D:\OBSIDIAN\.local\firebase-emulators'
    $env:XDG_CONFIG_HOME = 'D:\OBSIDIAN\.local\firebase-config'
    $env:CI = 'true'
    .local/firebase-tools/node_modules/.bin/firebase.cmd emulators:start --only firestore --project demo-obsidian

Use an explicit demo project, without login or production credentials. Firestore
binds to 127.0.0.1:8080; UI binds to 127.0.0.1:4000. firebase.json references the
deny-all rules and reviewed indexes. Data is ephemeral; no import/export or seed.
The CLI downloads official emulator artifacts into the configured workspace cache.

For real isolated tests, stop any development emulator occupying port 8080, then:

    powershell -NoProfile -File scripts/test_emulator.ps1

The runner starts/stops its own official emulator using demo-obsidian-test-<8 hex>.
The CLI and test project are identical so the rules apply to the tested database.
Environment variables are restored afterward. Fixtures clean only exact created IDs.
On Windows the runner also stops a lingering Java emulator only when both its local
JAR path and this run's unique project argument match.
Missing test opt-in is reported BLOCKED/skipped; explicitly invalid or unreachable
test configuration fails. There is no database fallback or delete-all endpoint.

See [Firebase emulator guidance](https://firebase.google.com/docs/emulator-suite/connect_firestore).

### Run applications

    .local/phase0-venv/Scripts/python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000

In another terminal:

    Set-Location D:\OBSIDIAN\frontend
    if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local }
    $env:NEXT_TELEMETRY_DISABLED = '1'
    npm.cmd ci --cache D:\OBSIDIAN\.cache\npm
    npm.cmd run dev

The frontend remains a launch notice. GET /health/live reports process liveness.
GET /health/ready is 200 only when configured and reachable, otherwise 503; no writes.
Local startup without project/host is allowed for liveness only; partial configuration
is invalid. Production startup requires a project; identity/reachability is lazy.

## Environment

| Variable | Consumer | Actual meaning |
| --- | --- | --- |
| APP_ENV | backend | development/test/production; invalid values rejected |
| CORS_ORIGINS | backend | Explicit-origin JSON array, default empty, wildcards rejected |
| FIREBASE_PROJECT_ID | backend | demo- locally; explicit non-demo/non-test in production |
| FIRESTORE_EMULATOR_HOST | backend | Loopback host:port, no scheme; required locally with project and ABSENT in production |
| GOOGLE_APPLICATION_CREDENTIALS | server ADC | Optional externally injected credential file; prefer workload identity |
| NEXT_PUBLIC_API_BASE_URL | frontend | Reserved non-secret API origin; no business client |
| OBSIDIAN_TEST_PROJECT_ID | tests | Exact isolated demo-obsidian-test-<8 hex> project |
| OBSIDIAN_TEST_EMULATOR_HOST | tests | Explicit loopback emulator host |
| FIREBASE_EMULATORS_PATH / XDG_CONFIG_HOME | CLI | Local emulator cache / configuration |
| JWT_* / PAYMENT_* | backend | Authentication and payment configuration; secrets are server-only |

Development/test uses APP_ENV=development (or test), FIREBASE_PROJECT_ID=demo-obsidian
and FIRESTORE_EMULATOR_HOST=127.0.0.1:8080. Production uses APP_ENV=production,
an explicit real project, emulator host absent (not empty), and available server ADC.
Missing/invalid identity fails closed and readiness returns 503.

Backend resolves backend/.env independently of launch directory; Next.js loads
frontend/.env.local. The root template is a reference only. Backend Firebase settings,
credentials and private keys never belong in NEXT_PUBLIC_* or Netlify variables.

## Checks

    python scripts/check_foundation.py
    .local/phase0-venv/Scripts/python -m compileall -q backend/app backend/tests
    .local/phase0-venv/Scripts/python -m pytest backend/tests -c backend/pyproject.toml -m 'not emulator' -p no:cacheprovider
    .local/phase0-venv/Scripts/python -m pip check
    powershell -NoProfile -File scripts/test_emulator.ps1

Run npm.cmd run lint and npm.cmd run typecheck from frontend. Ruff and MyPy run from the
project-local Python environment alongside compile, pytest and typed-model contracts.
ESLint 9 is pinned for Next.js plugin compatibility despite its deprecation warning.
Starlette TestClient has upstream httpx/AnyIO deprecation warnings.

## Historical foundation notes

The 29 composite indexes describe justified future business queries. Current ID and
single equality primitives need no new composite indexes. Emulator tests do not prove
production index readiness; staging index/IAM validation remains a release gate.
Business services, authentication, payment providers and reporting were added in later
phases. Netlify hosts Next.js; FastAPI is deployed separately with server-side Firestore
identity when production credentials are configured.

## Phase 2 authentication

For local auth tests, configure the backend with a non-committed key of at least 32
characters:

    APP_ENV=test
    FIREBASE_PROJECT_ID=demo-obsidian
    FIRESTORE_EMULATOR_HOST=127.0.0.1:8080
    JWT_SIGNING_KEY=<random-secret-at-least-32-characters>

The auth API is `/api/v1/auth/register`, `/login`, `/logout`, `/me`,
`/password-reset/request`, and `/password-reset/confirm`. Reset requests always return
the same generic message. Development/test reset delivery is exposed only through the
in-process test service hook; it is never returned by HTTP. The frontend only needs
`NEXT_PUBLIC_API_BASE_URL`; its auth cookie is HttpOnly and no signing secret is public.

Production rejects emulator settings and requires a non-demo project, ADC/workload
identity, and a non-test signing key. Refresh tokens, email delivery and dashboards are
not implemented.

Never delete the repository root, run git clean/reset --hard or recursively clean
source directories. Any future generated-artifact cleanup requires verification of
its exact generated absolute path inside D:\OBSIDIAN. No source files are deleted
and no release ZIP is created in Phase 2.

## Phase 3 event development

Run `scripts/seed_phase3.py` explicitly with either a local emulator and `demo-*`
project or the named production reference project `obsidian-b25e6`. It creates only
the Programming category and BYTE-KNIGHT reference event, validates existing records,
and never deletes or updates documents. The frontend calls FastAPI for events and never
uses Firebase credentials.

Phase 4 participant routes are `/api/v1/me/teams` and `/api/v1/me/registrations`.
Registrations are drafts with pending obligations; no provider checkout or fake payment
success is exposed. `scripts/seed_phase3.py` remains the only explicit development seed.

Payment configuration is server-side (`PAYMENT_PROVIDER`, provider credentials and
webhook secret). The deterministic test provider is accepted only in `APP_ENV=test`;
missing provider configuration returns a controlled 503. Browser code receives only
normalized payment state and never provider secrets.

Judging routes are `/api/v1/judge/*` and `/api/v1/admin/judging/*`. JUDGEs see only
active assigned events; ADMIN manages profiles, assignments, and criteria. Final result
publication is not implemented.

Result routes are `/api/v1/me/results`, `/api/v1/admin/results/*`, and the published
public event-result route. Certificate routes require published results and participant
ownership; verification uses the public certificate identifier and returns safe fields.

Attendance routes are `/api/v1/me/attendance` and `/api/v1/admin/attendance/*`.
Notification routes are `/api/v1/me/notifications*` and `/api/v1/admin/notifications`.
All browser data access remains through FastAPI.

Admin dashboard and reports are available under `/admin` and `/admin/reports`; report APIs
are `/api/v1/admin/dashboard` and `/api/v1/admin/reports/{kind}.{format}`. Export rows are
bounded to 100 records per request and use Firestore as the only source of truth.

The frontend route tree mirrors the API domains: `/events`, `/participant/*`, `/judge/*`,
and `/admin/*`. Configure `NEXT_PUBLIC_API_BASE_URL` per deployment; localhost is only the
development fallback.

## Phase 11 validation

Use `.local/phase0-venv` for Ruff, MyPy, pytest, compilation, and the runtime import audit.
The emulator suite runs with the project-local Java 21 runtime. Frontend typecheck, lint,
and the production build pass in an approved process environment. Do not replace live
API data with mocks to work around environment issues.

## Phase 11.1 environment setup

When Windows process restrictions cause `next build` to report `spawn EPERM`, run the build in an approved process environment; the application configuration does not need to disable validation. The emulator can use the project-local `work/jdk21/jdk-21.0.12.1+1` runtime by setting `JAVA_HOME` and prepending its `bin` directory for the emulator process only.

## Phase 12 deployment configuration

See [production-deployment.md](production-deployment.md) for the required/optional/development-only environment matrix, backend startup command, Firebase rules/index deployment, Netlify settings, smoke plan, and rollback guidance. The `.env.example` files are templates only; no `.env` or credential files are created.
