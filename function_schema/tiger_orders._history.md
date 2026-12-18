# tiger_orders._history

## Inputs
Verified paper TradeClient, account and timezone-aware ISO lower bound.

## Outputs
Yield all orders in a fixed millisecond interval using Tiger get_orders with page_token. Reject malformed, stalled or excessive pagination.

## SQL schema
No SQL access.
