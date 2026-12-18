# test_emquant_preview.test_order_fields

## Inputs
`test_order_fields(intents, symbol, side, expected_symbol, expected_business)`

## Outputs
Verify the exact eight documented fields, both directions and symbol formats, decimal precision and input immutability.

## Contract
[Eastmoney file-order specification](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html) and [gateway intent format](../docs/Protocol.md). Offline field mapping only. Never create a file, send a command, access a terminal or claim authorization.

## SQL schema
No SQL.
