# test_emquant_preview.test_invalid_scope

## Inputs
`test_invalid_scope(intents, key, value)`

## Outputs
Reject incorrect account, operation, identifier or run/binding on the original and invalid cancellation scope.

## Contract
[Eastmoney file-order specification](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html) and [gateway intent format](../docs/Protocol.md). Offline field mapping only. Never create a file, send a command, access a terminal or claim authorization.

## SQL schema
No SQL.
