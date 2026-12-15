# test_execution.test_settlement_floor_scope

## Inputs
Temporary Store with two accounts, symbols and dates.

## Outputs
Check that pending sell flags reuse only same-account, same-symbol and same-day observed values. Old data disappears when a holding leaves the account.

## SQL schema
SQLite meta(key TEXT PRIMARY KEY, value TEXT) as defined by src/broker_gateway/store.py Store.__init__. Read and upsert the account-specific cn_unsettled key. Its JSON contains a Shanghai trade_day and quantities by stock_id. No schema migration. BEGIN IMMEDIATE via Store.connect. Test uses temporary data only.

## Signature
`test_settlement_floor_scope(local_engine)`
