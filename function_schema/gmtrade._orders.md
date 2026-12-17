# gmtrade._orders

## Inputs
`_orders(rows)`

## Outputs
Map stable cl_ord_id, side and cumulative fills to v1 day orders. Reject unsupported or contradictory states.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
