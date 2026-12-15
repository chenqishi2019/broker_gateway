# test_futu.test_documented_simulation_endpoints_and_cash

## Inputs
Use the shared simulation_read_response fixture function, which rejects writes or non-simulation paths.
Isolated temporary local directories and explicitly fake broker/HTTP/WebSocket fixtures. No real tokens, accounts, SMTP or trades.

## Outputs
Behavior assertions for transport authentication, local permissions, durable order recovery or official HTTP mapping.

## SQL schema
Temporary Store ledger only, matching store.Store.__init__ contract; no production data.

## Signature
`test_documented_simulation_endpoints_and_cash(tmp_path)`
