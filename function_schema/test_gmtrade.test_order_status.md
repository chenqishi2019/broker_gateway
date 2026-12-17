# test_gmtrade.test_order_status

## Inputs
`test_order_status(sdk, status, filled, expected)`

## Outputs
Preserve cumulative fills for terminal and active orders, reject unresolved states.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
