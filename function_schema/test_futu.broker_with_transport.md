# test_futu.broker_with_transport

## Inputs
The synthetic OAuth grant defaults to trade:read. Tests requiring mutation must explicitly request a writable scope.
Isolated temporary local directories and explicitly fake broker/HTTP/WebSocket fixtures. No real tokens, accounts, SMTP or trades.

## Outputs
Behavior assertions for transport authentication, local permissions, durable order recovery or official HTTP mapping.

## SQL schema
Temporary Store ledger only, matching store.Store.__init__ contract; no production data.

## Signature
`broker_with_transport(tmp_path, handler, *, scope="trade:read")`
