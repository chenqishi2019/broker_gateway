# tiger_orders.paper_orders

## Inputs
Verified Tiger PAPER client, 17-digit local account, optional UTC ISO history_since.

## Outputs
Return current open orders plus history when requested. Coalesce consistent global IDs and reject conflicting reports or ambiguous command markers. No order writes.

## SQL schema
No SQL access.
