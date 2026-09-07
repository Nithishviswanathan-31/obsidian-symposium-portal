# Repository contract tests — implemented

`test_primitives.py` checks bounded SDK calls, cursor scope, batch contracts,
create-if-absent and the transaction wrapper using explicit unit doubles.
Real Firestore behavior is tested separately in `backend/tests/emulator/`.
Neither test layer implements or claims business workflows.
