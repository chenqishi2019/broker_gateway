# test_emquant_preview.test_invalid_intent

## Inputs
`test_invalid_intent(intents, key, value)`

## Outputs
Reject malformed symbols, unsupported instructions and inexact or invalid quantities or prices before mapping.

## Contract
[Eastmoney file-order specification](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html) and [gateway intent format](../docs/Protocol.md). Offline field mapping only. Never create a file, send a command, access a terminal or claim authorization.

## SQL schema
No SQL.
