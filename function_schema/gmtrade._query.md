# gmtrade._query

## Inputs
`_query(trade, account_id, token, *, activity=False)`

## Outputs
Use only the paper endpoint and require explicit login. Normal snapshots check cash and positions twice around day orders. An explicit activity read instead reconciles same-day orders and execution reports locally.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
