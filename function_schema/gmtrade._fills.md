# gmtrade._fills

## Inputs
`_fills(rows, orders, day)`

## Outputs
Return only verified type 15 trades from account-scoped same-day reports. Reject unsupported events, duplicate or missing execution IDs per order, mismatched orders, direction, symbol, limit or cumulative quantities.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
