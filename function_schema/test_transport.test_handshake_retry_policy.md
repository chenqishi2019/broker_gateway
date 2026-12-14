# test_transport.test_handshake_retry_policy

## Inputs
Temporary local_engine, monkeypatch and a sequence of HTTP statuses from a loopback WebSocket server. Uses fake credentials.

## Outputs
A failed upgrade disables execution. Only temporary HTTP 500/502/503/504 are retried with growing delay. Verify the original address, one resume after recovery, no redirects and no new orders.

## SQL schema
Only the existing local_engine temporary Store ledger. See store.Store.__init__.
