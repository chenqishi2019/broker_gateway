# gmtrade._orders

## Inputs
`_orders(rows, *, day=None)`

## Outputs
Map stable cl_ord_id, side and cumulative fills to v1 day orders. Reject unsupported or contradictory states. For explicit local activity include original status and require a matching Shanghai creation date.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
