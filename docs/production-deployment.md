# Production deployment

Phase 12 prepares deployment configuration; it does not deploy an account, create
credentials, or run production database commands.

## Prerequisites

**REQUIRED:** a Firebase project, Firestore enabled, deployed rules and indexes, a
server identity with Firebase Admin access, a FastAPI host, a Netlify site, an HTTPS
frontend origin, and an HTTPS FastAPI origin.

**OPTIONAL:** a production payment provider account. Payment checkout remains fail-closed
until the provider and its server-only secrets are configured.

**DEVELOPMENT ONLY:** `FIRESTORE_EMULATOR_HOST`, `demo-*` project IDs, localhost CORS/API
origins, `work/jdk21`, and the test payment provider.

## Environment matrix

| Variable | Purpose | Location | Required | Secret |
| --- | --- | --- | --- | --- |
| `APP_ENV` | runtime mode; use `production` | backend | yes | no |
| `FIREBASE_PROJECT_ID` | production Firestore project | backend | yes | no |
| `FIRESTORE_EMULATOR_HOST` | emulator endpoint | backend | absent in production | no |
| `CORS_ORIGINS` | explicit frontend HTTPS origins | backend | yes for browser access | no |
| `JWT_SIGNING_KEY` | JWT signing secret | backend secret manager | yes | yes |
| `JWT_ISSUER`, `JWT_AUDIENCE` | token validation contract | backend | yes | no |
| `NEXT_PUBLIC_API_BASE_URL` | FastAPI HTTPS origin | Netlify | yes | no |
| `PAYMENTS_ENABLED` | online payment-order creation switch; use `false` during maintenance | backend | yes | no |
| `PAYMENT_PROVIDER` | configured provider identifier; use `cashfree` | backend | optional | no |
| `CASHFREE_CLIENT_ID` | Cashfree server-side client identifier | backend | when Cashfree is enabled | no |
| `CASHFREE_CLIENT_SECRET` | Cashfree server-side API credential | backend secret manager | when Cashfree is enabled | yes |
| `CASHFREE_ENVIRONMENT` | Cashfree environment: `sandbox` or `production` | backend | when Cashfree is enabled | no |
| `CASHFREE_WEBHOOK_SECRET` | Cashfree webhook signature secret | backend secret manager | when Cashfree is enabled | yes |
| `CASHFREE_API_VERSION` | Cashfree API version; use `2025-01-01` | backend | when Cashfree is enabled | no |
| `CASHFREE_WEBHOOK_VERSION` | Cashfree webhook version; use `2025-01-01` | backend | when Cashfree is enabled | no |

The repository contains templates only. Never commit `.env`, service-account JSON,
private keys, or provider credentials.

## Firestore deployment

From the repository root, authenticate the Firebase CLI using the operator’s approved
identity and select the production project explicitly:

```powershell
firebase use <production-project-id>
firebase deploy --only firestore:rules,firestore:indexes
```

Review the generated diff and project target before deploying. Do not use collection
deletion or emulator cleanup commands against the production project.

## Backend deployment

Run the existing FastAPI application with a production ASGI server. The host must bind
the platform-provided port and must not depend on localhost:

```text
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Configure `APP_ENV=production`, the non-demo Firebase project ID, explicit HTTPS CORS
origins, the JWT secret, and the platform’s Application Default Credentials/workload
identity. Do not set `FIRESTORE_EMULATOR_HOST` or development credentials.

Verify `GET /health/live` for process liveness and `GET /health/ready` for Firestore
configuration/reachability. Readiness is a dependency check and should be used by the
hosting platform’s readiness probe.

## Frontend deployment

`netlify.toml` uses the existing Next.js build (`npm run build`) with Node 24. In Netlify
environment settings, set `NEXT_PUBLIC_API_BASE_URL` to the deployed FastAPI HTTPS URL.
Do not put backend secrets or Firebase Admin credentials in Netlify variables, especially
not in `NEXT_PUBLIC_*` variables.

## Payments

During temporary maintenance, configure the backend host with:

```text
PAYMENTS_ENABLED=false
PAYMENT_PROVIDER=cashfree
CASHFREE_ENVIRONMENT=sandbox
```

Registration remains available in this mode, but participant payment-order creation
fails closed and no provider order or payment-order record is created. Existing
payment verification and webhook handling remain available for existing records.

When production activation is complete, re-enable online payments with the following
backend configuration. Keep all credential values in the backend secret manager:

```text
PAYMENTS_ENABLED=true
PAYMENT_PROVIDER=cashfree
CASHFREE_ENVIRONMENT=production
CASHFREE_CLIENT_ID=<production>
CASHFREE_CLIENT_SECRET=<production>
CASHFREE_WEBHOOK_SECRET=<production>
```

Without valid provider credentials, checkout still fails closed; the API does not
report a fake successful payment.

## First Admin

No Admin account is created by startup. Use the separately approved, server-side
provisioning procedure for the first Admin, then rotate or remove any bootstrap access.
Never put Admin credentials in source, templates, seed scripts, or deployment logs.

## Smoke test

After deployment, run the smoke plan in this order: `/health/live`, `/health/ready`, public
events, participant login/profile, participant registration, payment-order creation,
provider-unavailable behavior when payments are not configured, Admin login/event access,
Judge login/assignment scope, score submission, result publication, certificate ownership,
attendance transitions, and notification ownership. Do not run a real payment transaction
without explicit production credentials and approval.

## Rollback

Keep the previous frontend deployment and backend release available for rollback. Revert
application releases through the hosting provider, and review Firestore rules/index changes
separately. Never roll back by deleting operational Firestore data.
