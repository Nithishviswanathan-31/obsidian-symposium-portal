# Architecture — Current production system

## IMPLEMENTED

Browser / Next.js (Netlify) → FastAPI → Firebase Admin SDK → Cloud Firestore.
Development/test uses the same Admin SDK with the Firestore Emulator.
Firestore is the only operational data source. No fallback, database synchronization,
operational cache, ORM or secondary persistence exists.

| Layer | Actual responsibility |
| --- | --- |
| api / schemas | Liveness and sanitized readiness HTTP contracts only |
| core | Immutable validated settings; future access-context/policy interfaces |
| db | Named Admin app/client, collections, safety and dependency facade |
| models | MutableDocument, stable IDs, UTC timestamps, strict integer paise/scores |
| repositories | Bounded reads, cursors, batch operations and transactions |
| domain / services | Firestore-backed authentication, events, registration, payments, judging, results, certificates, attendance, notifications, admin and reporting |

### Client lifecycle

One named obsidian Firebase Admin app and default-database client initialize lazily
under a process lock. Each worker binds to one environment/project/emulator endpoint.
Changing that identity within the process is rejected. Failed initialization is sticky:
fix configuration and restart, rather than repeatedly initializing a partial app.
The SDK client lives for the worker lifetime and is not closed per request.

Both project and emulator may be absent for local liveness-only startup. Otherwise
development/test requires both a demo- project and loopback host:port. Schemes, remote
hosts, credentials in host strings and invalid ports are rejected. Allowed hosts are
127.0.0.1, localhost and [::1]. Anonymous credentials are used only for the validated
emulator; ADC is never queried locally. The adapter sets the SDK emulator environment
variable even when settings came from backend/.env.

Production requires an explicit non-demo/non-test project and forbids an emulator
variable, including empty values. It uses Application Default Credentials, preferably
workload identity. An optional credential file must be injected server-side externally.
ADC resolution fails closed and exceptions are sanitized. Ambient emulator mismatches
are rechecked on client access. Production configuration and ADC failure paths have
contract tests; no real production credentials or production access have been tested.

Initialization is lazy, not a startup network check. A process may be alive while
Firestore is unavailable. Readiness remains HTTP 503 and repository access fails;
there is no fallback. Reference: [official Admin SDK setup](https://firebase.google.com/docs/admin/setup).

### Dependency and repository boundary

FastAPI get_database provides a FirestoreDatabase facade. It exposes typed repository
construction, an explicit native transaction boundary and readiness. This is not a
SQL-style session: no implicit request commit, rollback or unit-of-work abstraction.

Lists default to 25, cap at 100, sort by document ID and optionally take one scalar
equality filter. Cursors bind collection/filter and retain the last ID without a
cursor-document lookup. They are positions, not signed access tokens: future services
must supply authorized filters. Pagination is not a snapshot across requests. A full
last page can produce an empty continuation page; no lookahead read is performed.

Unique-field lookup reads at most two rows and rejects ambiguous matches. Batch get
accepts 1–100 unique IDs, uses one SDK call, restores order and represents missing IDs
as None. Batch write validates 1–100 typed create/replace operations then commits once
atomically. Replace is a full upsert; future optimistic updates require transactions.
There is no delete helper, collection wipe, offset, scan or custom field sorting.

create_if_absent transactionally reads a stable ID before creating it and never
overwrites an existing record. The native wrapper allows 1–5 retry attempts; callbacks
must read before writing and avoid external I/O because they can run again. Ordinary
read/batch RPCs use a five-second timeout with automatic retries disabled. Transaction
commit/retry behavior is the official SDK's; callers must bound transaction work.
No automatic domain version increment or business idempotency is implemented.

### Health, credentials and safety

GET /health/live reports process liveness only. GET /health/ready returns HTTP 200
only after a successful two-second, no-retry Firestore read; otherwise 503. Its response
contains only status, process_alive, firestore_configured and firestore_reachable.
The probe writes nothing; the probe document need not exist. No SDK errors, project
IDs, credential contents or file paths are logged or returned by application code.

All browser Firestore access stays denied. Admin SDK authorization uses server IAM
and bypasses browser rules; future FastAPI authorization is mandatory. No Firebase
SDK or backend credentials are present in the frontend.

Cleanup guards require test mode, emulator configuration, an isolated project matching
demo-obsidian-test-<8 hex> and exact project confirmation. Test fixtures delete only
their recorded document IDs. There is no generic destructive cleanup function.

Firebase Admin transitively depends on JWT, storage and HTTP credential-caching
libraries. This does not implement app authentication, object storage or operational
data caching. The application uses its Firestore and credential APIs only.

## PLANNED

Business document fields, invariants and query indexes are in
[Firestore schema](firestore-schema.md). Future authentication is FastAPI-managed JWT,
secure password hashing, sessions, logout and reset. AccessContext/AccessPolicy specify
identity, role, ownership, event, participant and judge-assignment inputs but do not
authenticate, extract principals or enforce policy. No fake authenticated user exists.

Every future Admin action requires ADMIN. Participants require ownership and judges
require current assignments. PUBLIC is unauthenticated. The public catalogue will be
live from Firestore via FastAPI. The server fee remains 20,000 paise, and BYTE_KNIGHT
must remain INDIVIDUAL.

## Historical Phase 1 scope

The original Phase 1 foundation did not include business services or production
deployment. Those capabilities were implemented in later phases documented below.
Netlify configuration targets frontend/.next; FastAPI needs a separate HTTPS Python
host with least-privilege Firestore identity.

## Phase 2 authentication foundation — IMPLEMENTED

FastAPI owns account creation, password verification, signed access tokens and session
validity. `users/{user_id}` stores identity fields plus a private Argon2id hash and
internal `session_version`; `participants/{user_id}` is created in the same Firestore
transaction. Email uniqueness uses a deterministic SHA-256 claim in `unique_claims`,
read inside the creation transaction, so concurrent registration has one winner.

Access tokens are short-lived HS256 JWTs with fixed algorithm, issuer, audience, expiry,
subject, session ID, token ID and session-version claims. A token is accepted only when
its user/session documents are valid and the session version matches. Logout revokes one
session transactionally. Password reset stores only a token hash and increments the user
session version transactionally, revoking earlier sessions without an unbounded scan.
Development/test reset delivery is in-process only and never returned by HTTP; no email
provider exists. No default ADMIN account is seeded.

The API provides register, login, logout, me, password-reset request and confirmation.
Responses exclude password/hash/token secrets. Dependencies require authentication or
PARTICIPANT/JUDGE/ADMIN; ownership returns not-found for another principal. Security
headers, explicit credentialed CORS, HttpOnly SameSite cookies and bounded in-memory
auth rate limiting are implemented. The limiter is per process; no Redis is added.

The Next.js foundation uses backend HttpOnly cookies and `credentials: include`. It
contains login/register forms, AuthProvider `/me` state, loading and 401 handling,
logout, and protected `/account`; there are no dashboards or mock users.

## Phase 2 NOT IMPLEMENTED

Event registration, payments, judging, results, certificates, notifications, attendance,
Admin business operations, email delivery, refresh tokens, distributed rate limiting,
participant dashboards and production deployment remain outside this phase.

## Phase 3 event foundation — IMPLEMENTED

Categories, events, venues and schedules are typed Firestore documents. Public catalogue,
detail and published schedule routes read live Firestore data. Admin routes require ADMIN
authorization server-side. Deterministic claims protect normalized names and event codes;
pricing is fixed at 20,000 paise and BYTE-KNIGHT is always individual. The explicit,
idempotent `scripts/seed_phase3.py` reference seed never runs at startup.

## Phase 4 registration foundation — IMPLEMENTED

Participant registration, event participations, teams, team members and payment
obligations are Firestore documents. A registration transaction claims each
`participant:event` pair in `registration_claims`, creates all participations and one
aggregate obligation, and leaves the registration `DRAFT` while payment is `PENDING`.
Team participations store a roster snapshot, so later roster changes cannot silently
change an existing participation. The external payment provider and settlement are
not implemented until Phase 5.

## Phase 5 payment foundation — IMPLEMENTED

Payment obligations remain the single charge source. Payment orders are bound to one
obligation, owner, INR currency and immutable integer-paise amount. Provider calls are
behind a `PaymentProvider` protocol; the deterministic test adapter is available only in
`APP_ENV=test`, while unconfigured production fails closed. Verified settlement updates
the obligation and registration atomically. Webhook event IDs are claimed in Firestore
for idempotency. No real provider credentials are committed.

## Phase 6 judging foundation — IMPLEMENTED

Judge profiles map one-to-one to JUDGE users. Event assignments use deterministic
judge/event IDs and transactional creation. Criteria are versioned documents; activating
a new version deactivates the prior version transactionally. Judges require an active
assignment for every protected operation. Scores use deterministic judge/participation/
criteria-version IDs, support DRAFT and SUBMITTED, and submitted scores are immutable.
Weighted totals use the integer sum of `score × weight`. Results and certificates remain
Phase 7.

## Phase 7 results and certificates — IMPLEMENTED

Results are deterministic event-participation snapshots aggregated from submitted scores.
Equal scores retain equal competition ranks (1, 1, 3) and create explicit tie documents.
Finalization and publication are separate Admin operations; finalized snapshots are
immutable. Certificates require published results, use deterministic award identities,
remain unpublished until Admin publication, and expose only safe verification fields.

## Phase 8 attendance and notifications — IMPLEMENTED

Attendance is keyed by event participation and transitions transactionally through
NOT_CHECKED_IN, CHECKED_IN, and CHECKED_OUT; the participation ID prevents duplicates.
Notifications are separate from recipient records. Recipient ownership controls reads and
mark-as-read, while deterministic claims deduplicate logical triggers. Admin operations
create notifications and attendance changes; participants only read their own records.

## Phase 9 Admin and reporting — IMPLEMENTED

Admin routes use the existing ADMIN dependency. Dashboard statistics and report rows are
produced by one bounded `AdminService`; exports share the same normalized rows for CSV,
minimal XLSX package output, and PDF-safe output. Admin mutations remain delegated to
domain services, while announcement creation records an audit entry. Reports exclude
passwords, tokens, provider credentials, and other secret fields.

## Phase 10 frontend integration — IMPLEMENTED

The Next.js App Router covers public, participant, judge, and Admin areas. Business calls
use FastAPI clients with credentialed requests and server-authoritative states. Pages
provide loading, empty, error, and mutation feedback while Firestore and provider
credentials remain outside browser code.

## Phase 11 release stabilization — IMPLEMENTED

Ruff, MyPy, compilation, the backend regression suite, and the runtime SQL import audit were run from the project-local environment. The application keeps the FastAPI → Firebase Admin SDK → Firestore boundary and browser Firestore deny-all rules.

The original Phase 11 environment gates were resolved in Phase 11.1: the emulator now
runs with the project-local Java 21 runtime and the production build completes in an
approved process environment.

## Phase 11.1 environment resolution — IMPLEMENTED

The production build and emulator gates were re-run. Next.js completes when executed outside the restricted child-process sandbox; no Next configuration workaround was retained. The Firestore Emulator runs with the project-local Temurin Java 21 runtime, scoped to the emulator process.

## Phase 12 production deployment configuration — IMPLEMENTED

Production uses FastAPI with Application Default Credentials/workload identity, Firestore rules and indexes from the repository, explicit HTTPS CORS origins, and a required host-managed JWT signing key. Netlify builds Next.js with Node 24 and receives only the non-secret `NEXT_PUBLIC_API_BASE_URL`. Payment credentials remain backend-only and checkout fails closed when the provider is not configured.
