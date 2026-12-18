# test_emquant_preview.test_cancel_rejected

## Inputs
`test_cancel_rejected(intents, key, value)`

## Outputs
Reject foreign accounts, scanners, missing identities, stale terms, invalid fill quantities, unresolved states and terminal targets.

## Contract
[Eastmoney file-order specification](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html) and [gateway intent format](../docs/Protocol.md). Offline field mapping only. Never create a file, send a command, access a terminal or claim authorization.

## SQL schema
No SQL.
