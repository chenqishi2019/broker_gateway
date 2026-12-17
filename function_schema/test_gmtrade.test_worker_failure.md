# test_gmtrade.test_worker_failure

## Inputs
`test_worker_failure(monkeypatch)`

## Outputs
Child failures never disclose SDK diagnostics and login errors stay distinct.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
