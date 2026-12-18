# test_login_tiger.test_login_tiger

## Inputs / Outputs — 2026-12-18
Isolated CLI fake OAuth and account discovery. Verify persisted read-only configuration, renewal, no secret output or automatic selection.

## SQL schema
No SQL.

On failed PAPER verification discard only the newly written account selection; retain an existing selection.
