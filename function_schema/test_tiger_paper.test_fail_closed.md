# test_tiger_paper.test_fail_closed

## Inputs
Synthetic invalid contract, scope, lease, order, receipt, or transport failure.

## Outputs
Fail before write or leave exactly one unknown write. Reject invalid cancellation receipts.

## SQL schema
No direct SQL.

Exercise conflicting sequence, account, extra legs, malformed positions, stale cancellation target and explicit versus ambiguous write errors.
