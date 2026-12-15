# execution.ExecutionEngine._annotate_settlement

## Inputs
One CN simulation snapshot and this account's outstanding placement and cancellation journal rows.

## Outputs
Attach the current persisted settlement floor as decimal-string unsettled_qty to each position without altering the adapter holdings or available_qty.

## SQL schema
SQLite meta(key TEXT PRIMARY KEY, value TEXT) as defined by src/broker_gateway/store.py Store.__init__. Read and upsert the account-specific cn_unsettled key. Its JSON contains a Shanghai trade_day and quantities by stock_id. No schema migration. BEGIN IMMEDIATE via Store.connect. Also consumes commands.command_json from Store.commands via the caller.

## Signature
`ExecutionEngine._annotate_settlement(self, snapshot: dict, commands: list[dict])`
