# emquant_preview._command

## Inputs
`_command(account_id, command, operation)`

## Outputs
Validate an emquant account reference, original nonempty run, positive integer binding epoch, operation and command ID. Return the payload dictionary. No live policy, expiry or account proof is implied.

## Contract
[Eastmoney file-order specification](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html) and [gateway intent format](../docs/Protocol.md). Offline field mapping only. Never create a file, send a command, access a terminal or claim authorization.

## SQL schema
No SQL.
