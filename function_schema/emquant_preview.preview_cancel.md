# emquant_preview.preview_cancel

## Inputs
`preview_cancel(account_id, scan_name, command, original, snapshot)`

## Outputs
Return only the original sid and an empty comment when cancellation explicitly targets the matching local placement, account/run/binding, one scanner and a unique, confirmed working order with identical terms. Never infer terminal status or use a different key as sid.

## Contract
[Eastmoney file-order specification](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html) and [gateway intent format](../docs/Protocol.md). Offline field mapping only. Never create a file, send a command, access a terminal or claim authorization.

## SQL schema
No SQL.
