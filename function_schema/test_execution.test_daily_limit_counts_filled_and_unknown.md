# test_execution.test_daily_limit_counts_filled_and_unknown

## Inputs
Isolated temporary local directories and explicitly fake broker/HTTP/WebSocket fixtures. No real tokens, accounts, SMTP or trades.

## Outputs
Behavior assertions for transport authentication, local permissions, durable order recovery or official HTTP mapping.

## SQL schema
Temporary Store ledger only, matching store.Store.__init__ contract; no production data.

## Signature
`test_daily_limit_counts_filled_and_unknown(local_engine)`
