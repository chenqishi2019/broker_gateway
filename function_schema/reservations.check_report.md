# reservations.check_report

## Inputs
One CN simulation placement payload, the previous broker result envelope and a single matched broker order.

## Outputs
For positive cumulative fills require a finite positive average price and an integral share count before accepting partial or terminal reports.
Raises GatewayError if the broker reports an incompatible symbol, quantity, limit price, direction, cumulative fill or order identity. Returns None for consistent reports.

## SQL schema
No SQL. Previous result and payload come from commands.result_json and commands.command_json via Store.commands, schema defined in Store.__init__.

## Signature
`check_report(payload: dict, previous: dict, order: dict)`
