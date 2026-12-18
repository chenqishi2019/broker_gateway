# tiger_orders.check_order_page

## Inputs
method (active_orders or orders) and decoded Tiger data mapping.

## Outputs
Validate explicit items, cancellation indicators and pagination before SDK 3.9.5 transforms them. Reject unknown raw states and contradictory quantities. Translate verified PartiallyFilled to Submitted with nonzero cumulative fills in place so the pinned SDK derives PARTIALLY_FILLED.

## SQL schema
No SQL access.
