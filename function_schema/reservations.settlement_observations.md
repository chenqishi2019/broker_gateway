# reservations.settlement_observations

## Inputs
CN positions, visible working orders and unresolved account ledger commands.

## Outputs
Map each stock_id to qty less broker sellable quantity when no sell is pending for that stock. Otherwise emit None to preserve the previous clean observation.

## SQL schema
No SQL. Inputs include commands.command_json read via Store.commands, schema defined by Store.__init__.

## Signature
`settlement_observations(snapshot: dict, commands: list[dict])`
