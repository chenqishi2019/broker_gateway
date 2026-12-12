# test_execution.test_only_selected_accounts_are_uploaded

## Inputs
Isolated temporary local directories and explicitly fake broker/HTTP/WebSocket fixtures. No real tokens, accounts, SMTP or trades.

## Outputs
Behavior assertions for transport authentication, local permissions, durable order recovery or official HTTP mapping.

## SQL schema
Temporary Store ledger only, matching store.Store.__init__ contract; no production data.

## Signature
`test_only_selected_accounts_are_uploaded(local_engine)`
