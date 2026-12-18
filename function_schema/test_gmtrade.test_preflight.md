# test_gmtrade.test_preflight

## Inputs
`test_preflight(monkeypatch, outcome, status)`

## Outputs
Check isolated bounded invocation and redacted result on successful load, unexpected native exit, timeout, isolation failure and invalid SDK.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
