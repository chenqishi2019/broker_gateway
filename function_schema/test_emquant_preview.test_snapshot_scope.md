# test_emquant_preview.test_snapshot_scope

## Inputs
`test_snapshot_scope(intents)`

## Outputs
Reject unknown or mixed snapshots and any reuse of an existing sid, including terminal orders.

## Contract
[Eastmoney file-order specification](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html) and [gateway intent format](../docs/Protocol.md). Offline field mapping only. Never create a file, send a command, access a terminal or claim authorization.

## SQL schema
No SQL.
