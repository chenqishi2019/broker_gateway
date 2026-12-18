# test_emquant_preview.test_cancel_fields

## Inputs
`test_cancel_fields(intents, status, filled)`

## Outputs
Check exact cancellation fields for confirmed working orders, unfilled and partially filled. Verify no input mutation.

## Contract
[Eastmoney file-order specification](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html) and [gateway intent format](../docs/Protocol.md). Offline field mapping only. Never create a file, send a command, access a terminal or claim authorization.

## SQL schema
No SQL.
