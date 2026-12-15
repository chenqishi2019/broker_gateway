# store.Store.unsettled_quantities

## Inputs
Local account reference, Shanghai date YYYY-MM-DD and complete per-position observations. A None observation denotes a pending sell.

## Outputs
Return current nonnegative integer floors by stock ID. During a pending sell retain only a value previously measured for that account, symbol and date. Reset omitted symbols and stale dates.

## SQL schema
SQLite meta(key TEXT PRIMARY KEY, value TEXT) as defined by src/broker_gateway/store.py Store.__init__. Read and upsert the account-specific cn_unsettled key. Its JSON contains a Shanghai trade_day and quantities by stock_id. No schema migration. BEGIN IMMEDIATE via Store.connect.

## Signature
`Store.unsettled_quantities(self, account_ref: str, trade_day: str, observations: dict[str, int | None])`
