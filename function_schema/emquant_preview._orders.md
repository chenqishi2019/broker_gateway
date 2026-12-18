# emquant_preview._orders

## Inputs
`_orders(account_id, snapshot)`

## Outputs
Require a parsed day-order list for the specified account, explicit string sid on every row (possibly empty for manual orders), never infer an empty list from missing data.

## Contract
[Eastmoney file-order specification](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html) and [gateway intent format](../docs/Protocol.md). Offline field mapping only. Never create a file, send a command, access a terminal or claim authorization.

## SQL schema
No SQL.
