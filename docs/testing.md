# Testing strategy — Phase 1 foundation

IMPLEMENTED: configuration, initialization, typed-document, collection, repository,
safety, SQL-import/dependency and API contract tests. Real emulator tests separately
exercise SDK persistence, concurrency, transactions, batch atomicity and deny-all rules.
The emulator marker is never replaced by test doubles. Without explicit test project
and host it skips with a BLOCKED reason; configured but unreachable infrastructure fails.

| Layer | Location | Phase 1 |
| --- | --- | --- |
| Structure | `tests/test_foundation.py` | Standard-library checks of foundation files and invariants |
| Unit | `backend/tests/unit/` | Config, safety, singleton/ADC, documents, collections, SQL gate |
| API | `backend/tests/api/` | Liveness/readiness, no credential output, production docs disabled |
| Repository | `backend/tests/repositories/` | Bounded SDK interaction contracts using explicit unit doubles |
| Integration | `backend/tests/emulator/` | Real persistence, races, pagination, rollback, batch atomicity, browser denial |
| Authorization | `backend/tests/authorization/` | Planned role, ownership and judge-scope tests |
| Frontend | `frontend/` | Typecheck, lint and build; interaction tests added with features |

Use pytest markers from `backend/pyproject.toml`. API tests use FastAPI TestClient;
see [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/).
Repository contract doubles verify call shape and fail-before-I/O validation; they do
not prove transaction semantics. Those are tested with the actual Firestore Emulator.
There is no alternate operational database. No business or provider behavior is claimed.

## Run Phase 1 tests

From the root, use the project-local Python environment:

    .local/phase0-venv/Scripts/python -m pytest backend/tests -c backend/pyproject.toml -m 'not emulator' -p no:cacheprovider
    powershell -NoProfile -File scripts/test_emulator.ps1

The runner starts the official emulator with a random `demo-obsidian-test-<8 hex>`
project, passes that same project to tests, then stops it. Test fixtures delete only
their exact recorded IDs after the safety guard and client-project checks; no wipe
endpoint is used. Do not set test variables to a running development or production
project. Production ADC success is covered by SDK doubles, not real production access.
The test fixture allows one ten-second emulator warm-up read before testing the
separate two-second readiness contract. On Windows, the runner stops a lingering Java
process only when both its exact workspace emulator JAR path and unique project ID
match this run. It never stops unrelated Java processes.

## PLANNED business acceptance matrix — NOT IMPLEMENTED

| Workflow | Cases before the feature can ship |
| --- | --- |
| Registration | DRAFT created with owned selections; obligation leaves DRAFT; only settlement confirms; history/detail ownership; invalid/closed event rejected |
| Duplicate prevention | Concurrent same-person/event submissions yield one claim; same idempotency key replays; changed payload conflicts; overlapping team rosters rejected |
| BYTE & KNIGHT | Individual registration without any team; team supplied rejected; malformed event/admin capability change cannot introduce team requirement |
| Teams | Owner/consent validation; min/max boundaries; ineligible member; owner included; roster modification races with registration lock |
| Capacity/waitlist | Last-slot concurrency; no oversell; FIFO promotion; expired holds released once; waitlist is uncharged; late settlement reconciled |
| Payments | Client fee tampering; default 15000 paise per entry; aggregate/currency enforcement; wrong order/owner; forged signature; unknown provider; uncertain timeout |
| Payment idempotency | Duplicate/out-of-order webhooks; browser callback/webhook race; one payment cannot settle two obligations; no double capacity increments |
| Authentication | Hash verification; expiry/issuer/audience/algorithm checks; refresh rotation/replay; logout revocation; single-use reset expiry; no account enumeration or secret response fields |
| Judge assignment | Unassigned event denied; scoped participant denied; inactive judge denied; assignment revocation during submission; assigned roster listing bounded |
| Scores | Version/range/weight validation; owned drafts; submitted immutability; incomplete required judges prevent finalization; criteria revision handling |
| Results | Known fixed-point aggregates; deterministic ties/ranks; frozen inputs; retryable paged build; incomplete builds cannot publish; repeat finalization idempotent |
| Certificates | Confirmation/attendance eligibility; winner published rank policy; deterministic duplicate prevention; frozen team membership; owner-only download; minimal public verification; revocation |
| Notifications | Recipient ownership for read/list/mark-read; deterministic fanout retry; no duplicate inbox entries; cursor resume; unread filtering |
| Attendance | Participant/event scope; confirmed membership required; duplicate check-in/out; checkout without check-in rejected; concurrency |
| Admin | Every mutation and private report tested with all four roles; missing/revoked token denied; successful action audit is sanitized |
| Firestore rules | Browser unauthenticated and authenticated reads/writes denied across collections, including public events; test separately from Admin SDK |

## Isolation, concurrency and release gates

Use a unique demo project per run and loopback emulator host. Fixtures must fail
before database I/O if emulator configuration is absent or points outside loopback.
Use a synchronization barrier to race independent clients, then assert committed
documents/counters, not just HTTP status. Tests must clean only their exact demo
project and tolerate transaction retries. No provider network calls inside transactions.

Emulator tests cannot prove production IAM, index readiness or real provider behavior.
Before launch, add isolated staging checks for deployed indexes and least-privilege IAM,
provider sandbox signature/settlement tests, and full browser → FastAPI → Firestore
workflows. Production smoke tests must not create real charges or expose secrets.
These are future gates, not Phase 2 results.

## Phase 2 authentication coverage — IMPLEMENTED

The emulator suite covers atomic user/participant creation, deterministic email claims,
concurrent duplicate registration, Argon2id non-disclosure, successful/wrong/inactive
login, `/me`, logout/revocation, malformed/issuer/audience/algorithm JWT rejection,
generic reset requests, one-use and expired reset tokens, reset session-version
revocation, PARTICIPANT/JUDGE/ADMIN helper behavior and ownership isolation. Unit/API
contracts cover configuration, secret sanitization, security headers and the no-SQL
runtime gate. Frontend lint, typecheck and production build validate its cookie-based
request contract; no mock auth data exists.

## Phase 3 coverage

Phase 3 covers category/event/venue/schedule validation, uniqueness, fixed pricing,
BYTE-KNIGHT invariants, public visibility and Admin authorization. Transaction tests
require the Firestore emulator and are never replaced by mocks.

Phase 4 coverage adds participant ownership isolation, individual/team eligibility,
duplicate and concurrent registration claims, team membership uniqueness, roster
snapshots, registration history/detail, aggregate 15,000-paise obligations, and
non-confirmation before payment settlement.

Phase 5 checks cover fixed integer-paise pricing, ownership, provider-unconfigured
fail-closed behavior, order retry identity, amount/currency/signature validation,
settlement confirmation, failed-payment safety, webhook idempotency and Admin payment
visibility.

Phase 6 covers JUDGE role enforcement, assignment scope and duplicate claims, criteria
version transitions, assigned participant reads, score validation, draft/submitted
lifecycle, immutable submissions, deterministic weighted aggregation, and multi-judge
isolation.

Phase 7 covers deterministic aggregation/ranking, equal-score ties, idempotent repeated
finalization/publication, immutable snapshots, participant/team result visibility,
certificate eligibility and duplicate claims, publication/ownership, verification, and
certificate download boundaries.

Phase 8 covers transactional check-in/check-out transitions, duplicate and ownership
protection, recipient read state, notification deduplication, Admin-only creation, and
participant notification isolation.

Phase 9 checks cover Admin authorization, dashboard/report access, deterministic report
headers and export formats, secret exclusion, bounded report limits, and audit creation.

Phase 10 verification audits route coverage, frontend API contracts, no-browser-secret and
no-mock-data rules, TypeScript, lint, and production build behavior.

## Phase 11 release validation

The historical Phase 11 checks recorded the Java 25 and Windows process limitations of
that environment. Phase 11.1 resolved them with project-local Java 21 and an approved
build process; the final Phase 13 audit records the current results below.

## Phase 13 final audit

The historical Phase 11 environment blockers are resolved: the project-local Java 21
runtime runs all 19 emulator tests, and the Next.js production build completes in an
approved process environment. The current final audit also passes backend tests, Ruff,
MyPy, compile, runtime import checks, frontend typecheck/lint/build, security gates, and
the SQL, mock-data, pricing, and localhost audits. Live Firebase and Cashfree checks are
reported as NOT CONFIGURED when production credentials are absent; no production data or
real payment transaction is used by the test suite.

## Phase 11.1 validation update

The complete Firestore Emulator suite now passes: 27 tests. The Next.js production build now passes when run outside the restricted process sandbox and produces all 35 routes. The emulator run also validated the corrected transaction uniqueness checks.

## Phase 12 deployment validation

Production configuration validation covers production JWT secret requirements, emulator rejection, explicit CORS, deny-all browser Firestore rules, secret exclusion, zero runtime SQL imports, and the Netlify/Next build settings. Payment provider absence remains an explicit fail-closed state.
