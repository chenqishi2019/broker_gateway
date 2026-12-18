# test_gmtrade.test_preflight_blocked

## Inputs
`test_preflight_blocked(monkeypatch)`

## Outputs
Skip subprocess on unsupported host or absent or incompatible SDK and dependencies. Never read credentials or report an account check.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
