# Architecture — Phase 0

This is a fresh foundation. Business behavior below is a design contract, not an
implementation or a claim of production readiness.

```text
Browser / Next.js (Netlify)
           |
           | HTTPS, authenticated requests where required
           v
FastAPI (separately hosted Python service)
           |
           | Firebase Admin SDK using server identity (future adapter)
           v
Cloud Firestore (production) / Firestore Emulator (local)
```

## Boundaries

| Layer | Responsibility |
| --- | --- |
| `api` | HTTP validation, authenticated principal, role and ownership enforcement |
| `schemas` | Explicit request/response contracts with no private document leakage |
| `services` | Use cases, permission scope, transactions and orchestration |
| `domain` | Lifecycle and eligibility invariants, integer money and score policy |
| `models` | Typed Firestore document shapes; no ORM |
| `repositories` | Bounded queries, document mapping and transactional access |
| `db` | One Firebase Admin SDK client per worker and explicit environment selection |
| `core` | Configuration, future security primitives and safe observability |

Only composition, settings and process liveness are currently implemented. The
Firebase Admin SDK dependency will be added with the adapter, not initialized here.
No operational persistence, fallback, database synchronization, secondary database,
SQL driver or cache exists. Firestore is the sole future source of truth.

## Runtime and security design

FastAPI manages authentication and JWTs; Firebase Authentication is not planned.
PUBLIC means unauthenticated access, not a stored privileged user role. Stored roles
are PARTICIPANT, JUDGE and ADMIN. Registration creates PARTICIPANT only. Admin and
judge provisioning needs an explicit privileged workflow; no default admin account.

Future authentication must implement Argon2id password hashing; short-lived signed
JWTs with fixed algorithm, issuer, audience, expiry and subject validation; session
records and revocation; rotating hashed refresh tokens; logout and session validation.
Session records live in Firestore. Password reset responses must not disclose account
existence. Store one-use reset-token hashes with expiry and atomically consume them;
reset revokes sessions. Never return or log passwords, tokens or secrets.

Use HttpOnly, Secure cookies with a documented same-site/cross-site deployment policy
when implementing browser sessions. Cross-site cookies require CSRF protection,
explicit allowed origins and credentials configuration. Phase 0 CORS allows only
configured origins, GET requests and no credentials; it is not an authentication
mechanism. Deployment must not enable authenticated cross-origin behavior until the
session and CSRF tests pass. Rate limiting and password-reset delivery are future
requirements, with no Redis or other operational database introduced.

Every Admin action requires ADMIN on the server. Participant ownership comes from
the authenticated principal. Judge access requires an active assignment and matching
event/participation scope for both reading and writing. UI visibility is not access
control. Firestore browser access is denied, including public collections: public
catalogue and certificate verification go through sanitized FastAPI responses.
Admin SDK uses IAM and bypasses client security rules, so API checks are mandatory.

Use workload identity / Application Default Credentials on the backend host. If a
service-account file is unavoidable, inject it server-side at runtime. Never place
credentials in Next.js, Netlify variables, source control or public assets. Production
startup must later reject emulator configuration, absent identity and invalid signing
configuration. Local/test startup must require a demo project and loopback emulator;
it must never silently reach a live project when the emulator is unavailable.

## Business design decisions

- Every chargeable event entry costs **20,000 paise (INR 200)**. This is a server
  policy, not client input or an environment override. For the initial design, a team
  entry is one charge, and multiple entries total `20000 × entry_count`; this billing
  unit must be confirmed before implementing checkout. Event fee snapshots must
  equal that constant. No tax/discount/provider fee behavior is assumed.
- BYTE & KNIGHT has immutable event code `BYTE_KNIGHT`, capability INDIVIDUAL, no
  team reference and team bounds of null. The API must enforce this even on Admin
  edits. Other TEAM events require valid min/max sizes.
- Registration has only DRAFT and CONFIRMED. Creating an obligation leaves it DRAFT;
  verified full settlement confirms it. Payment states belong to obligations/orders.
- The public catalogue comes from Firestore via FastAPI, with bounded queries and no
  compile-time catalogue or application caching. Admin changes must be visible on
  the next request after commit. Draft events must never leak through detail routes.
- The [schema](firestore-schema.md) defines duplicate claims, capacity, waitlist,
  frozen team rosters, judge assignments and immutable final result revisions.

## Payment boundary (design only)

Define a provider interface when checkout is implemented: create order, verify returned
payment, verify raw webhook signature, retrieve authoritative settlement. Services
use normalized provider responses; SDK details remain in adapters. No fake-success
provider is part of production behavior. If a provider is not configured, checkout
must fail closed. No Razorpay functionality is implemented, configured or tested.

Bind every provider order to a Firestore obligation, amount, currency and owner.
Persist an order attempt before external I/O; use provider-supported idempotency and
reconcile uncertain timeouts. Never call a payment provider from a retried Firestore
transaction. A signed webhook still needs order/amount/currency/status validation.
Store provider event/payment claims to make webhook replay and callback races safe.
Late settlement after a capacity hold expires needs a recorded reconciliation/refund
case; it must not oversell or silently confirm. Refund provider behavior is deferred.

## Deployment architecture (not deployed)

Netlify builds `frontend/` and publishes `.next` with its Next.js adapter. Only the
public API URL belongs in the frontend environment. FastAPI runs separately on a
Python-capable HTTPS service with a least-privilege Firestore identity. Backend host,
domain, session cookie policy and production Firebase project remain unselected.
Deploy deny-all rules and the reviewed indexes to that project before enabling
business endpoints. Build/index deployment and real-provider sandbox verification
are release gates, not completed work. No hosting resources have been provisioned.

Reference: [Netlify Next.js support](https://docs.netlify.com/build/frameworks/framework-setup-guides/nextjs/overview/).
