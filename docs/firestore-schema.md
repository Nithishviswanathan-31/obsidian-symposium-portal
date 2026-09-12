# Initial Firestore schema

## Manual UPI additions (implemented)

| Collection | Purpose |
| --- | --- |
| `payment_settings` | Admin-managed `manual_upi` organizer details and exact QR bytes as a validated PNG/JPEG data URI; default QR path `/payment/phonepe-qr.png`. |
| `payment_proofs` | Private PNG/JPEG bytes, MIME, owner and timestamp; maximum 700 KiB. Only owner/Admin API access. Client Firestore access remains denied. |

Manual payments reuse `payment_orders` (`provider=MANUAL_UPI`) and `payment_obligations`.
The obligation holds the current `manual_payment_id`; rejected attempts remain in the
orders collection. Submission and review effects commit atomically. Approved orders
contain the immutable receipt snapshot, verifier and timestamp. The registration and
all its event-specific roster participations settle through the shared obligation.

**Phase 1: generic Firestore foundation implemented; business documents and workflows planned.**
Central collection names, typed mutable document conventions, bounded repositories,
batch operations and native transaction helpers now exist. No production business
documents have been created. The business fields and lifecycle contracts below remain
PLANNED; review them before implementing business queries or services.

The implemented repository supports ascending document-ID pagination with an optional
single scalar equality filter, direct ID lookup, unique-field lookup limited to two
matches, one-RPC batch get (1–100 IDs), atomic batch create/replace (1–100 documents),
and create-if-absent in a retried transaction. Lists default to 25 and cap at 100.
Cursors bind the collection/filter and preserve the last ID without fetching that
document again. A full final page may yield an empty next page. Cursors are positions,
not authorization. There is no custom field sorting, offset, deletion helper, bulk scan,
automatic version increment or domain permission implementation.

**Index review:** these generic shapes use automatic single-field/document-name indexes.
All 29 existing composite indexes below remain justified PLANNED business query shapes;
no arbitrary or additional indexes were added for Phase 1. Their order and fields were
reviewed against the table, and no index deployment is claimed.

## Phase 2 authentication documents — IMPLEMENTED

`users` adds `email`, `normalized_email`, `full_name`, `role`, `is_active`, private
Argon2id `password_hash`, and internal `session_version` to the common mutable fields.
New accounts are PARTICIPANT; PUBLIC is not stored. `participants/{user_id}` stores
`user_id`, optional college/course/year/contact/profile fields, active state and common
fields. User and participant creation is one transaction.

`unique_claims/{sha256(namespace\\0normalized_email)}` stores one email claim and target
user. `auth_sessions/{session_id}` stores user, timestamps, expiry, revocation and
bounded metadata; it never stores a raw token. `password_reset_tokens/{random_id}`
stores only a token hash, user ID, expiry and used state. Reset consumption, password
replacement and session-version revocation are one transaction. Auth lookups are
bounded; Phase 2 adds no composite indexes.

## Conventions and bounded access

Documents use string foreign IDs, UTC Firestore timestamps, integer paise and integer
score units. Common fields are `schema_version: 1`, `created_at`, `updated_at` and
`version` (optimistic concurrency). Immutable records omit mutable timestamps/version.
Use explicit nulls where listed; queried fields must always be present.

IMPLEMENTED: `MutableDocument` also exposes string `id`, which comes from the Firestore
document path and is omitted from the stored body. Conflicting stored IDs are rejected.
Timezone-aware Python timestamps normalize to UTC; naive timestamps and reversed
created/updated times are rejected. `Paise` and `ScoreUnits` are strict integers (no
float/string/bool coercion); paise cannot be negative. Version/schema version start at
1. Future transactional services must enforce optimistic versions; the base model
does not implement that policy. Batch `replace` is explicitly a full-document upsert.

`U` means a server-generated UUID persisted once. `H(a,b,...)` means lowercase SHA-256
of a UTF-8 canonical JSON array of the typed string components (compact separators,
no ASCII escaping). Never concatenate ambiguous strings. IDs are immutable and never
derived from display names. Codes are uppercase ASCII identifiers. A hash involving
email is an internal uniqueness key, not anonymization and never a public identifier.

All list queries default to 25 documents and cap at 100. Use validated cursor
pagination with stable document-ID ordering after the listed sort fields; no offsets.
Query IDs and equality filters are derived from authorization scope. Use batch get
for a bounded page of referenced documents, never one read per list row. Small label
snapshots are permitted for historical records, not competing sources of live truth.
No giant arrays, joins via full collection scans or operational cache/sync layer.

Proposed application limits for initial transactions: at most 10 selected events,
at most 20 members per team, and at most 400 writes per transaction, with payload
size checked too. Reject larger requests before beginning. Team min/max values must
fit those limits. Large result builds and notification fanout use resumable bounded
batches and an atomic publication pointer. No background scheduler is built yet.

## Required collections

Fields below are the initial document contracts in addition to common metadata.
`?` denotes nullable. State labels other than registration are proposed design values.

| Collection | Stable document ID | Principal fields and ownership |
| --- | --- | --- |
| `users` | U | `email_normalized`, `password_hash`, `role` (PARTICIPANT/JUDGE/ADMIN), `active`, `token_version`; private, no public serialization |
| `participants` | user ID | `user_id`, `display_name`, `college_id`, `department`, `year`, `contact_phone?`; self and ADMIN |
| `colleges` | U | `name`, `name_sort`, `active`; referenced by participants |
| `events` | immutable event code | `code`, `name`, `short_label`, `category_id`, `capability` (INDIVIDUAL/TEAM), `min_team_size?`, `max_team_size?`, `fee_paise=15000`, `currency=INR`, `capacity`, `reserved_count`, `confirmed_count`, `waitlist_enabled`, `waitlist_capacity`, `waitlist_count`, `next_waitlist_sequence`, `registration_open`, `active`, `published`, `status` (DRAFT/SCHEDULED/LIVE/COMPLETED/ARCHIVED), `description`, `mechanics`, `rules`, `restrictions`, `criteria_version?`, `result_revision?`, `sort_order`; ADMIN edits |
| `event_categories` | immutable category code | `name`, `short_label`, `sort_order`, `active` |
| `teams` | U | `owner_participant_id`, `event_id`, `name`, `member_count`, `roster_version`, `status` (FORMING/LOCKED); event-specific, owner manages before lock |
| `team_members` | H(team ID, participant ID) | `team_id`, `participant_id`, `role` (OWNER/MEMBER), `joined_at`, `consent_at`; only validated, consenting participants count |
| `team_invitations` | U | `team_id`, `inviter_user_id`, `invitee_user_id`, `status` (PENDING/ACCEPTED/REJECTED); invitee accepts or rejects, and pending invitations do not count as membership |
| `registrations` | U; request replay resolved by uniqueness claim | `participant_id` (payer/owner), `status` (DRAFT/CONFIRMED), bounded `participation_ids`, `payment_obligation_id?`, `confirmed_at?`; one checkout may contain several event entries |
| `event_participations` | H(event ID, subject type, subject ID) | `event_id`, `registration_id`, `owner_participant_id`, `subject_type` (INDIVIDUAL/TEAM), `participant_id?`, `team_id?`, bounded `member_participant_ids`, `roster_version?`, `entry_label_snapshot`, `state` (WAITLISTED/RESERVED/CONFIRMED/RELEASED), `waitlist_sequence?`, `hold_expires_at?`, `fee_paise=15000`, `currency=INR`; exactly one subject reference |
| `payment_obligations` | H(registration ID, revision) | `registration_id`, `participant_id`, bounded `participation_ids`, `amount_paise`, `currency=INR`, `state` (OPEN/SETTLED/EXPIRED/REVIEW_REQUIRED), `settled_order_id?`, `settled_at?`; immutable amount snapshot from server |
| `payment_orders` | U; request key resolved by uniqueness claim | `obligation_id`, `participant_id`, `provider`, `provider_order_id?`, `provider_payment_id?`, `amount_paise`, `currency`, `status` (CREATING/CREATED/VERIFIED/FAILED/REVIEW_REQUIRED), `idempotency_key_hash`, `verified_at?`; provider IDs have uniqueness claims |
| `attendance` | H(scope, event ID or SYMPOSIUM, participant ID) | `scope` (EVENT/SYMPOSIUM), `event_id?`, `participant_id`, `participation_id?`, `checked_in_at`, `checked_out_at?`, `checked_in_by`, `checked_out_by?`; ADMIN mutation, one attendance record per scope/person |
| `judges` | user ID | `user_id`, `display_name`, `expertise`, `active`; ADMIN manages profile and account |
| `judge_assignments` | H(event ID, judge ID) | `event_id`, `judge_id`, `scope` (EVENT/PARTICIPATIONS), `active`, `criteria_version`, `assignment_version`; explicit participant scope uses child `subjects/{participation_id}` documents |
| `evaluation_criteria` | H(event ID, version) | `event_id`, `version_number`, `state` (DRAFT/LOCKED), bounded `items` with stable criterion IDs, label, integer maximum and basis-point weight; locked versions immutable |
| `score_submissions` | H(event ID, criteria version, participation ID, judge ID) | `event_id`, `participation_id`, `judge_id`, `criteria_version`, `assignment_version`, bounded criterion scores, `weighted_total_units`, `state` (DRAFT/SUBMITTED/FINALIZED), `submitted_at?`, `finalized_at?`; assigned judge writes drafts/submits, server validates totals |
| `event_results` | H(event ID, revision) | `event_id`, `revision`, `criteria_version`, `state` (BUILDING/FINALIZED/PUBLISHED), `input_cutoff`, `input_digest`, `row_count`, `build_cursor?`, `finalized_at?`, `published_at?`; child `entries/{participation_id}` stores subject, aggregate integer score, competition rank and tie ID |
| `result_ties` | H(result ID, aggregate score) | `event_id`, `result_id`, `rank`, `aggregate_score_units`, `entry_count`, `resolution` (SHARED_RANK/RESOLVED), `resolution_reason?`, `resolved_by?`; membership is on result entries, not unbounded arrays |
| `certificates` | H(participant ID, event ID, certificate type) | `participant_id`, `event_id`, `participation_id`, `team_id?`, `certificate_type` (PARTICIPATION/WINNER), `rank?`, `result_id?`, `state` (CREATED/PUBLISHED/REVOKED), `verification_token_hash`, `issued_at`, `published_at?`, `template_version`, minimal immutable recipient/event snapshots; one certificate per person/event/type |
| `notifications` | U; logical deduplication via uniqueness claim | `created_by`, `event_id?`, `title`, `body`, `kind`, `audience`, `fanout_state`, `fanout_cursor?`; ADMIN/event workflow creates |
| `notification_recipients` | H(notification ID, user ID) | `notification_id`, `user_id`, `event_id?`, `read` (boolean), `read_at?`; only recipient reads/marks read |
| `announcements` | U | `title`, `body`, `event_id?`, `published`, `published_at?`, `created_by`; public API filters published |
| `venues` | U | `name`, `location`, `capacity`, `active`; ADMIN manages |
| `schedules` | U | `event_id`, `venue_id`, `starts_at`, `ends_at`, `published`; ADMIN manages, public reads published only |
| `audit_logs` | U, or H(operation ID, action) for retried writes | `actor_user_id`, `action`, `entity_type`, `entity_id`, `request_id`, `outcome`, allowlisted `change_summary`; append-only through service, ADMIN reads; no passwords/tokens/raw payment payloads |

## Supporting integrity and authentication collections

These remain Firestore records, not additional databases. They are necessary because
Firestore does not provide relational unique constraints or application sessions.

| Collection | Stable ID | Fields / purpose |
| --- | --- | --- |
| `unique_claims` | H(namespace, normalized key components) | `namespace`, `target_id`, `request_digest?`, `expires_at?`; user email uniqueness, provider order/payment IDs, API request idempotency, notification dedup and certificate verification token lookup; server-only |
| `registration_claims` | H(event ID, participant ID) | `event_id`, `participant_id`, `participation_id`, `registration_id`, `state`, `hold_expires_at?`; claims every team member as well as individual entries |
| `auth_sessions` | U | `user_id`, `refresh_token_hash`, `token_version`, `expires_at`, `revoked_at?`; authoritative revocation/rotation state |
| `password_reset_tokens` | hash of cryptographically random token | `user_id`, `expires_at`, `used_at?`; atomically consumed once, raw token never stored |
| `payment_webhook_events` | H(provider, provider event ID) | `provider`, `provider_event_id`, `payload_digest`, `order_id?`, `state` (RECEIVED/PROCESSED/REVIEW_REQUIRED), `processed_at?`; sanitized replay/reconciliation journal |
| `team_membership_claims` | participant user ID | Active-team uniqueness claim; server-only and maintained with active team membership |

Expiry is checked by application code. Future TTL cleanup is optional housekeeping,
never the mechanism that revokes a token or frees a capacity claim. Do not delete
permanent uniqueness, payment, certificate or audit claims through TTL. Retention and
personal-data erasure policies require review before production.

## Transaction and lifecycle contracts

### Registration, teams and capacity

1. Resolve authenticated participant, selected live events and an idempotency claim.
   Same key with a different request digest is a conflict. Reject duplicate event IDs.
2. Read all applicable events, teams, membership records, participant profiles and
   deterministic registration claims before writing. Validate active/open events,
   restrictions, owner, roster consent and min/max size. BYTE_KNIGHT must always be
   INDIVIDUAL with null team ID, even if a malformed event document says otherwise.
3. In one Firestore transaction create DRAFT registration, event participations and
   per-person claims, lock rosters and increment reserved counters. Concurrent claims
   for the same participant/event cannot both succeed. Membership changes also read
   and update the team document so they conflict with roster locking.
4. Create an OPEN obligation at the server-computed total only for reserved entries.
   The proposed initial policy accepts a checkout only when all selected entries can
   reserve capacity; a full event can instead be joined as a separate, single-event
   waitlist DRAFT with no obligation. Do not charge a waitlisted entry.
5. Promote the lowest waitlist sequence transactionally when capacity becomes free,
   reserve a bounded hold and then create its obligation. Expiry/release transitions
   free counters and claims atomically. Registration remains DRAFT; it does not acquire
   a fabricated payment status. Released participation can be rebound to a new DRAFT
   only after the old hold/order is terminal or under reconciliation; old registration
   snapshots retain its history. The expiry/promotion worker is future work.
6. Settlement atomically marks the obligation SETTLED, payment order VERIFIED, all
   entries CONFIRMED and registration CONFIRMED; reserved counters become confirmed
   counters exactly once. It rechecks valid holds, roster and capacity. Partial or
   late payments are reconciliation cases and do not auto-confirm.

Capacity is measured in event entries (individuals or teams), not people. Event Admin
edits cannot reduce capacity below reserved + confirmed, invalidate locked team bounds,
or change capability after claims exist. Membership changes and competing registrations
must be tested under actual concurrent emulator transactions.

### Payments and idempotency

The registration/obligation persists before external order creation. Order creation
uses a deterministic idempotency claim but a stable generated order document ID.
Provider calls happen outside transactions. Verification binds order ID, payment ID,
signature, status, currency and amount to stored server expectations. A transaction
claims the provider payment ID and webhook event, validates the order/obligation,
and settles once. Replays return the recorded outcome; mismatched payloads conflict.
Verified provider settlement is the authority, not browser success or client fees.
Ambiguous provider timeouts require reconciliation before creating another charge.

### Judging and results

Assignments either cover an event or point to explicit participation child documents;
authorization reads the relevant assignment/subject in the score transaction. Removing
an assignment concurrently must invalidate the write. A criteria version locks when
scoring opens; edits create a new version with an explicit rescore policy. Validate
criterion IDs, ranges and weights on every write. Drafts are editable; submitted scores
are immutable to the judge. Admin finalization requires all required active assigned
judges to submit, or a recorded exclusion decision, then freezes the event's score input
revision. Reopen/rescore creates a new revision instead of changing published history.

Use integer fixed-point arithmetic: criterion values stored in hundredths, weights
in basis points (sum 10000); define one documented half-up rounding step at each
judge total. Event aggregate is the arithmetic mean of required judge totals, rounded
half-up to an integer unit. Version this policy with the criteria. Missing scores are
an error, not zero. Judge rosters/scopes freeze with the input revision so two builds
with identical input produce identical output.

Build result entries in bounded pages from finalized score input. Sort descending
aggregate score, then ascending participation ID for deterministic display. Equal
scores share competition rank (1, 1, 3); ID order never invents a winner. Record ties
separately. Build completion checks row count and input digest before atomically
setting FINALIZED. Publishing updates the event's `result_revision` pointer and result
state atomically. Readers never see BUILDING entries. A documented Admin tie resolution
creates a new revision with reason and audit record. Participant/team views read only
published results they are allowed to access; ADMIN can inspect draft builds.

### Certificates, notifications and attendance

Certificate eligibility requires confirmed participation and event check-in; WINNER
also requires a published finalized result and a rank within the event's approved
award policy (still to be configured before issuance). Team certificates are issued
individually to the frozen roster. Creation transaction checks eligibility and the
deterministic certificate ID. Public verification uses a high-entropy token and returns
only minimal published/non-revoked certificate details. Owner downloads require an
authenticated participant and a published certificate. Render the download from
Firestore certificate data and a versioned template; no file store is required in the
initial design. Correction/revocation is audited and does not duplicate an issuance.

Notification fanout enumerates a bounded audience page, persists a resumable cursor
and creates recipient documents with deterministic IDs. Retries cannot create duplicate
inbox items. Recipient reads and read-state mutations bind user ID to the principal.
Do not embed an unbounded recipient array in a notification document.

Check-in transaction validates the participant and, for event scope, confirmed roster
membership. An existing check-in is idempotent. Check-out requires an existing open
check-in; duplicates return the same recorded checkout. Re-entry/history beyond one
check-in/out per scope is not assumed. All mutations are ADMIN-only and audited.

## Index and query plan

`firestore.indexes.json` declares the following composite indexes in this order.
All use COLLECTION scope. Equality columns precede order columns. ASC/DESC refer to
the ordering in the file. Firestore adds the final document-name tiebreaker; cursors
must retain it. Additional query shapes require an index change and emulator/API
tests before repository code. Emulator tests do not prove production index readiness.

| # | Collection | Equality filters | Ordered fields | Use |
| --- | --- | --- | --- | --- |
| 1 | events | active, published | sort_order ASC | Public catalogue |
| 2 | events | active, published, category_id | sort_order ASC | Category catalogue |
| 3 | registrations | participant_id | created_at DESC | Owner history |
| 4 | registrations | status | created_at DESC | Admin queue |
| 5 | teams | owner_participant_id | created_at DESC | Owner teams |
| 6 | team_members | participant_id | joined_at DESC | Participant memberships |
| 7 | event_participations | event_id, state | created_at ASC | Event roster |
| 8 | event_participations | event_id, state | waitlist_sequence ASC | Waitlist promotion |
| 9 | event_participations | state | hold_expires_at ASC | Expiring reservations |
| 10 | payment_obligations | participant_id | created_at DESC | Owner payments |
| 11 | payment_orders | obligation_id | created_at DESC | Payment attempts |
| 12 | payment_orders | status | created_at ASC | Reconciliation queue |
| 13 | attendance | scope, event_id | checked_in_at DESC | Event/symposium desk |
| 14 | attendance | participant_id | checked_in_at DESC | Participant history |
| 15 | judge_assignments | judge_id, active | event_id ASC | Judge assignments |
| 16 | judge_assignments | event_id, active | judge_id ASC | Admin event panel |
| 17 | score_submissions | event_id, criteria_version, state | participation_id ASC, judge_id ASC | Bounded result inputs |
| 18 | score_submissions | judge_id, event_id | updated_at DESC | Judge score worklist |
| 19 | event_results | event_id | revision DESC | Admin result history |
| 20 | certificates | participant_id, state | issued_at DESC | Owner certificates |
| 21 | notification_recipients | user_id | created_at DESC | Inbox |
| 22 | notification_recipients | user_id, read | created_at DESC | Unread inbox |
| 23 | announcements | published | published_at DESC | Public announcements |
| 24 | schedules | published | starts_at ASC | Public programme |
| 25 | schedules | event_id, published | starts_at ASC | Event programme |
| 26 | audit_logs | entity_type, entity_id | created_at DESC | Entity audit history |
| 27 | audit_logs | actor_user_id | created_at DESC | Actor audit history |
| 28 | participants | college_id | created_at DESC | Admin college filter |
| 29 | event_participations | member_participant_ids ARRAY_CONTAINS, state | created_at DESC | Own individual/team entries |

Single-field indexes cover one-field lists (categories by sort_order, colleges by
name_sort, schedules by venue_id, team members by team_id, results entries by rank,
ties by result_id, all Admin chronological lists). Direct IDs cover detail reads,
assignment subjects, certificate verification via claim, tokens and duplicate claims.
Pagination through result entries by rank includes document ID to preserve tie order.
Dashboard/report counts use Firestore aggregation queries on reviewed bounded filters,
not loading every document. Long exports page through a stable cutoff.

Sensitive and large content fields have single-field indexing disabled in the JSON:
password/token hashes, event prose, criterion maps, score maps and notification/audit
bodies. These fields are never used to search. Token lookups use document IDs or
uniqueness claims. Indexes are configuration only; none have been deployed.

References: [Firestore transactions](https://firebase.google.com/docs/firestore/manage-data/transactions),
[Firestore indexes](https://firebase.google.com/docs/firestore/query-data/index-overview).

## Phase 3 fields and indexes

`event_categories`, `events`, `venues`, and `schedules` use UTC timestamps and versioned
typed documents. Deterministic claims in `unique_claims` protect normalized names and
codes. Added indexes support public event visibility ordered by code and published
schedules ordered by event date.

Phase 4 adds `registrations`, `event_participations`, `teams`, `team_members`, and
`payment_obligations`. `registration_claims` uses a deterministic hash of participant
and event IDs for transactional duplicate protection. Team membership IDs are stable
`team_id:participant_id` keys. Participation records preserve a roster snapshot at
registration time. Payment obligations aggregate 15,000 paise per selected event and
remain `PENDING`; registration status remains `DRAFT` until a later settlement phase.

Phase 5 adds payment-order documents and uses `payment_webhook_events` for webhook
idempotency. Obligation states are `PENDING`, `PAID`, `FAILED`, `CANCELLED`, and
`REFUNDED`; orders record provider identifiers and immutable amounts. Full settlement
sets `amount_paid_paise`, marks the obligation `PAID`, and confirms its registration in
one transaction. Provider secrets remain server-only.

Phase 6 uses `judges`, `judge_assignments`, `evaluation_criteria`, and
`score_submissions`. Criteria contain an event, version, and ordered items with criterion
IDs, maximum scores, and weights. Score documents retain judge, participation, event,
criteria version, integer weighted totals, status, notes, and submission timestamp.

Phase 7 uses `event_results` keyed by event participation, `result_ties` keyed by event
and rank, and `certificates` keyed by participant/event/type/result. Result snapshots
retain the submitted score payload used for aggregation. Certificate identifiers are
public verification handles; ownership and publication are enforced by FastAPI.

Phase 8 uses `attendance`, `notifications`, and `notification_recipients`. Attendance
documents use event participation IDs as stable document IDs. Recipient documents use
`notification_id:user_id`; notification claims in `unique_claims` deduplicate logical
triggers without merging unrelated messages.

Phase 9 reads the operational collections through bounded repositories for Admin lists and
reports. Audit records use `audit_logs` with actor, action, entity, metadata, and timestamp;
metadata must remain secret-free. No summary cache or secondary database was introduced.

## Release validation

The Phase 11 audit found no forbidden SQL runtime imports, no browser Firestore access, and no additional collections or indexes needed for stabilization. Emulator-dependent behavior must be validated once a supported Java runtime is available; production application code continues to fail closed when emulator configuration is invalid.

## Phase 11.1 validation update

The Java 21 emulator run passed all 19 emulator tests. Transaction claim checks use Firestore snapshot existence semantics, preserving deterministic uniqueness without introducing a second data store.

## Phase 12 deployment boundary

Production deployment changes no Firestore schema. Rules remain deny-all for browser clients, indexes deploy from `firestore.indexes.json`, and FastAPI remains the only operational authority through Firebase Admin SDK.
