# test_execution.test_settlement_hold_survives_restart

## Inputs
Temporary simulated CN position, local and broker sell orders, lagging and updated available balance, restart and cancellation.

## Outputs
Verify unsettled shares stay separate from sell freezes. Sellable quantity must remain bounded before and after restart. Confirmed cancellation releases its remaining shares.

## SQL schema
SQLite meta(key TEXT PRIMARY KEY, value TEXT) as defined by src/broker_gateway/store.py Store.__init__. Read and upsert the account-specific cn_unsettled key. Its JSON contains a Shanghai trade_day and quantities by stock_id. No schema migration. BEGIN IMMEDIATE via Store.connect. Test uses temporary Store commands and events only.

## Signature
`test_settlement_hold_survives_restart(working_engine)`
