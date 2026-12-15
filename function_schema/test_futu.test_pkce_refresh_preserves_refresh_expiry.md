# test_futu.test_pkce_refresh_preserves_refresh_expiry

## Inputs
Isolated temporary local directories and explicitly fake broker/HTTP/WebSocket fixtures. No real tokens, accounts, SMTP or trades.

## Outputs
Confirm refreshed scopes reflect the response used to access the simulation API.
Behavior assertions for transport authentication, local permissions, durable order recovery or official HTTP mapping.

## SQL schema
Temporary Store ledger only, matching store.Store.__init__ contract; no production data.

## Signature
`test_pkce_refresh_preserves_refresh_expiry(tmp_path)`
