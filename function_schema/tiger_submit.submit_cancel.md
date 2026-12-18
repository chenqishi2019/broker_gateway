# tiger_submit.submit_cancel

## Inputs
Verified client, PAPER account and global order ID from local command journal.

## Outputs
Cancel once by matching global ID. Keep outcome accepted until later terminal report.

## SQL schema
No direct SQL.

Only send after verifying a unique active PAPER order by global identifier, exact marker, local command terms and cumulative fill floor.
