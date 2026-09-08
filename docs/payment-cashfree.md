# Cashfree hosted checkout

OBSIDIAN uses Cashfree as its online payment provider. Firestore payment
obligations, payment orders, idempotency claims, settlement, registration
confirmation and on-spot manual payment remain owned by the existing payment
service.

The backend creates orders against Cashfree's Payment Gateway API using API
version `2025-01-01`. Sandbox uses `https://sandbox.cashfree.com/pg`; production
uses `https://api.cashfree.com/pg`. The browser receives only the Cashfree
`payment_session_id` and opens the hosted checkout through
`https://sdk.cashfree.com/js/v3/cashfree.js`.

Required backend environment variables are server-only:

- `PAYMENT_PROVIDER=cashfree`
- `CASHFREE_CLIENT_ID`
- `CASHFREE_CLIENT_SECRET`
- `CASHFREE_ENVIRONMENT=sandbox` or `production`
- `CASHFREE_WEBHOOK_SECRET`
- `CASHFREE_API_VERSION=2025-01-01`
- `CASHFREE_WEBHOOK_VERSION=2025-01-01`

The frontend may set the non-secret `NEXT_PUBLIC_CASHFREE_ENVIRONMENT` to the
same checkout mode. No Cashfree credential is a frontend variable.

Cashfree must whitelist the hosted frontend domain before checkout is opened:

`Developers / Whitelisting → https://obsidian-symposium-portal.netlify.app`

The webhook endpoint remains `/api/v1/payments/webhook`. It verifies the raw
body with `x-webhook-signature`, `x-webhook-timestamp`, and
`x-webhook-version` before parsing. Payment success is independently verified
with Cashfree's order and payment APIs; a webhook or browser redirect alone
cannot confirm a registration.

Official references:

- https://www.cashfree.com/docs/payments/online/web/redirect
- https://www.cashfree.com/docs/api-reference/payments/latest/overview
- https://www.cashfree.com/docs/api-reference/payments/latest/payments/webhooks
- https://www.cashfree.com/docs/payments/online/webhooks/signature-verification
