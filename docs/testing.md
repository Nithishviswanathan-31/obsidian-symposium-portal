# Testing strategy — foundation only

Tests are introduced with each implemented boundary. The initial executable checks
exercise file/configuration structure and the real FastAPI liveness surface. There
are no skipped/pass-only business tests that imply missing functionality works.

| Layer | Location | Phase 0 |
| --- | --- | --- |
| Structure | `tests/test_foundation.py` | Standard-library checks of foundation files and invariants |
| Unit | `backend/tests/unit/` | Settings validation |
| API | `backend/tests/api/` | Liveness, limited API surface, production docs disabled |
| Repository | `backend/tests/repositories/` | Planned Firestore contracts |
| Integration | `backend/tests/emulator/` | Planned emulator workflows and transactions |
| Authorization | `backend/tests/authorization/` | Planned role, ownership and judge-scope tests |
| Frontend | `frontend/` | Typecheck, lint and build; interaction tests added with features |

Use pytest markers from `backend/pyproject.toml`. API tests use FastAPI TestClient;
see [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/).
Future repository tests must execute against Firestore Emulator, not SQLite or an
in-memory database standing in for transaction semantics. Pure unit tests may use
explicit test doubles for external provider responses; they never enter production.

## Required future acceptance matrix

| Workflow | Cases before the feature can ship |
| --- | --- |
| Registration | DRAFT created with owned selections; obligation leaves DRAFT; only settlement confirms; history/detail ownership; invalid/closed event rejected |
| Duplicate prevention | Concurrent same-person/event submissions yield one claim; same idempotency key replays; changed payload conflicts; overlapping team rosters rejected |
| BYTE & KNIGHT | Individual registration without any team; team supplied rejected; malformed event/admin capability change cannot introduce team requirement |
| Teams | Owner/consent validation; min/max boundaries; ineligible member; owner included; roster modification races with registration lock |
| Capacity/waitlist | Last-slot concurrency; no oversell; FIFO promotion; expired holds released once; waitlist is uncharged; late settlement reconciled |
| Payments | Client fee tampering; exact 20000 paise per entry; aggregate/currency enforcement; wrong order/owner; forged signature; unknown provider; uncertain timeout |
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
These are future gates, not Phase 0 results.
