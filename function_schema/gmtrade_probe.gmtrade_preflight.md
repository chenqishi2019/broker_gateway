# gmtrade_probe.gmtrade_preflight

## Inputs
`gmtrade_preflight()`

## Outputs
Return SDK version, Linux glibc and CPython readiness, protobuf pin, native_status, account_checked=False and redacted blockers. Only explicit channel diagnostics launch a bounded isolated child with empty environment and no input.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
