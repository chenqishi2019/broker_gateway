# test_futu.test_receipt_and_history_identity

## Inputs
Isolated mock HTTP transport with malformed receipts and synthetic current/history orders.

## Outputs
Require matching average fill prices on overlapping nonzero cumulative fills. Ignore equivalent decimal formatting.
Reject malformed or mismatched IDs, collapse identical reports and reject conflicting reports without network access.

## SQL schema
No SQL.

## Signature
`test_receipt_and_history_identity(tmp_path)`
