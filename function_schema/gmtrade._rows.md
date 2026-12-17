# gmtrade._rows

## Inputs
`_rows(account_id, request, query, response)`

## Outputs
Read one explicitly scoped SDK protobuf collection. Require status zero, bytes and matching account_id on every row.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
