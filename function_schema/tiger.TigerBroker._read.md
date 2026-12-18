# tiger.TigerBroker._read

## Inputs
Fixed read operation, optional selected account policy and optional reconciliation time. Read private tiger.json with paper_account and either auth=oauth2 alone or legacy tiger_id/private_key plus optional token. Reject unknown or mixed configuration.

## Outputs
Require exactly one matching account through get_managed_accounts and verify PAPER before reading broker data. In OAuth mode reject any other profile; legacy signatures still filter unrelated profiles. Return the account list, working orders or a stable snapshot. Fail closed on history requests or attempts to enable execution. Suppress provider exception details.

## SQL schema
No SQL access.
