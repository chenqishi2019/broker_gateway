# reservations.order_resources

## Inputs
A reconciled CN simulation snapshot with broker-available cash, frozen_cash, positions and active orders. Pass this account's outstanding place/cancel journal rows only, after matching order IDs and remarks.

## Outputs
For sales cap available_qty by total quantity less same-day unsettled_qty and listed sell orders, then subtract unlisted sells.
Validate cumulative shares and prices on external active orders before using the outstanding quantity.
Reject active orders with incompatible cumulative quantities and incomplete external identities.
Decimal spendable cash, a symbol to sellable quantity mapping and total open buy notional. Deduct only uncovered broker holds for visible orders. Count missing accepted placements separately, using their last confirmed cumulative fill. Unknown or conflicting records raise GatewayError. Cancellation requests do not reserve twice.

## SQL schema
No direct SQL. Receives command_id, state, command_json and result_json read by Store.commands from commands defined by Store.__init__.

## Signature
`order_resources(snapshot: dict, commands: list[dict])`
