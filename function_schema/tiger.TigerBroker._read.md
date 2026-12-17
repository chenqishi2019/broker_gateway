# tiger.TigerBroker._read

## Inputs
Fixed read operation, optional selected account policy and optional reconciliation time.

## Outputs
Revalidate explicit exact account and PAPER through get_managed_accounts before reading broker data. Return the account list, working orders or a stable snapshot. Fail closed on history requests or attempts to enable execution. Suppress provider exception details.

## SQL schema
No SQL access.
