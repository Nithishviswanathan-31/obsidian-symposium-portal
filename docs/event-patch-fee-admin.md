# Event PATCH, standard fee and additional Admin

## Diagnosis and request path

The edit page `frontend/app/admin/events/[eventId]/page.tsx` called
`updateAdminEvent` in `frontend/lib/events.ts`, which sent PUT to
`/api/v1/admin/events/{eventId}`. The backend CORS methods exclude PUT, so
credentialed cross-origin browser saves fail preflight. The backend previously
had only PUT for full event edits and PATCH for `/status`. The event document
and service also rejected all prices except 20000 paise; the form hard-coded it.
No `backend/app/api/v1/events.py` exists. `api/admin.py` and `services/admin.py`
serve dashboard/report operations; event editing is in `api/events.py` and
`services/events.py`. There is no symposium ID, ownership field, or tenant route
in this single-symposium model. Unknown symposium fields are rejected.

The form now loads GET `/api/v1/admin/events/{eventId}` and sends only changed
editable model fields using PATCH to that path. It sends `fee_paise` as an
integer, not rupees, with `credentials: include`. `require_admin` authenticates
the existing session and requires the existing ADMIN role. The response is the
updated EventResponse object, not a wrapper. On success the page navigates to
`/admin/events?updated=1`, reloads the list and shows the success message.
Firestore transaction reads `events/{eventId}`, validates the merged model and
active category, maintains event-code uniqueness claims, and updates supplied
fields plus version/timestamp. It does not replace the document.

## Pricing and historical records

The default in `app/core/pricing.py` is 15000 paise. New registrations and quotes
multiply each selected event's stored fee by that event's selected roster size.
Neither browser amounts nor permanent team size control pricing. Admin fee
edits therefore affect subsequent registrations. A standard event costs 150,
300, 450 or 600 rupees for 1, 2, 3 or 4 selected participants respectively.

Payment obligations retain their original amount snapshots. Manual UPI,
verification, receipts and reports read those amounts; they do not reprice an
old obligation from current event fees. Misleading browser-side per-event
estimates were removed because old registrations have no per-event price
snapshot. The accurate stored aggregate remains visible. Cashfree remains
disabled; manual UPI remains active.

No production data was changed. After a separately authorized deployment, an
Admin must edit each intended standard symposium event and set Fee (paise) to
15000. The new seed definitions also use 15000, but do not run the full event
seed merely to change prices: it rewrites other event details. Do not update
payment obligations, orders, receipts or historical registration documents.

The old-number audit retained HTTP 200 status codes, field/image size limits,
XML namespaces and contact addresses. Payment-provider fixtures with explicit
20000-paise obligations remain as compatibility coverage. `phase3-report.md`
is a historical implementation report. Active defaults, seeds, roster tests,
UI fixtures and current architecture/testing documentation were updated.

## Create the requested second Admin privately

The actual password was not supplied. No production account was created.
Use a trusted interactive PowerShell terminal with the existing production
service-account/ADC and secure environment configuration already provisioned.
Do not paste passwords into commands, environment files, or chat.

1. Set the working directory to `D:\OBSIDIAN`.
2. Ensure the existing production configuration has APP_ENV=production,
   FIREBASE_PROJECT_ID=obsidian-b25e6, a valid JWT_SIGNING_KEY, and no
   FIRESTORE_EMULATOR_HOST. Use the existing secure configuration mechanism.
3. Run `.\.local\phase0-venv\Scripts\python.exe backend/scripts/bootstrap_admin.py --additional`.
4. Enter an existing normal Admin email and password when prompted. The script
   authenticates through AuthService, verifies ADMIN, and revokes this temporary
   session. Then enter `kishan23122007@gmail.com`, the person's full name, and
   the intended new password twice at hidden prompts. It refuses visible-input
   fallback and refuses an existing target email.
5. Verify login and dashboard, registrations, participants, teams, events,
   payments and reports access. No Super Admin role exists or is created.

The existing Argon2 hasher, user document, email uniqueness claim and audit log
are used transactionally. The default bootstrap mode still refuses when an
Admin already exists. Additional mode rechecks the authorizing Admin's active
role inside the transaction. Neither passwords nor hashes appear in responses.
Request-validation responses omit input values that could contain passwords.

## Participant field review

Name, student/register ID, phone, WhatsApp, college and department are strings.
Email uses EmailStr; request passwords use SecretStr backed by the existing
Argon2 hash. Year and semester are integers. Profile updates do not accept
password or email; password changes use the existing password-reset contract.
No parallel authentication system or plaintext password field was added.

## Verification limits

Backend: 120 tests pass outside the emulator; the complete isolated Firestore
suite passes 43 tests. Ruff, MyPy, compileall, runtime import audit, frontend
typecheck, lint and production build pass. Frontend request/form contract tests
run with `cd frontend; node --test tests/event-request.test.mjs`.
Browser interaction remains unverified: the available browser inventory was
empty and creating an in-app tab returned `Browser is not available: iab`.
No real account or payment was exercised. Production account role/hash checks
remain pending; emulator accounts verify the creation mechanism.
