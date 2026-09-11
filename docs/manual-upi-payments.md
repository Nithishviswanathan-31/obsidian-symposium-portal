# Manual UPI registration workflow

Online gateway orders default to disabled (`PAYMENTS_ENABLED=false`). Manual UPI
submission defaults to enabled (`MANUAL_PAYMENT_ENABLED=true`). Cashfree adapters,
verification code and checkout components remain available for a future deliberate
gateway activation; participant routes currently render only the manual flow.

Registration validates events, capacity, leader ownership and selected active team
members, prices each selected member at ₹200 per event, and atomically creates
registration, participations, duplicate claims and the shared obligation. The review
quote is read-only; REGISTER recalculates and validates before committing.

Admin → Payments contains the review queue and organizer payment settings.
The pending queue supports loading subsequent pages of 100 submissions. Settings
are persisted in Firestore without a deployment. Only existing ADMIN-role users may
edit settings, review payments or access another participant's proof. No new Finance
role bypass has been introduced.

The exact initial QR asset must be supplied at
`frontend/public/payment/phonepe-qr.png`. It was absent during implementation. The
page displays the configured UPI ID when the QR cannot load. No QR was regenerated.
Admin can subsequently upload the organizer's exact PNG/JPEG through settings.

Proof images are private Firestore documents, capped at 700 KiB and 20 megapixels.
PNG/JPEG MIME and image bytes are validated with Pillow. Image bytes are served only
through owner/Admin authenticated endpoints with `private, no-store` and `nosniff`.
Firestore client access remains denied by the existing rules. No signed public URL,
storage credential or client-provided filesystem path is used.

Submission requires UTR, screenshot, or both. One unresolved submission is allowed
per obligation. Rejection requires a reason and permits a new attempt. Approval is
transactional and idempotent: the order, obligation, registration, immutable receipt,
notification and audit commit together. Event-specific roster participations remain
linked to that registration and shared obligation, preserving existing settlement.
Admin must match the transaction against actual organizer UPI history; the image
itself never triggers settlement.

Payment reports include method, UTR, verification status and reviewer timestamps.
The existing bounded report architecture caps each report at 100 obligations.

Validation uses `scripts/test_emulator.ps1` and synthetic browser data only. The
browser fixture `backend/scripts/manual_payment_ui_fixture.js` is loaded explicitly
by the test browser and is never imported by the application.
