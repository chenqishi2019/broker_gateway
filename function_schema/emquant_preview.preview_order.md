# emquant_preview.preview_order

## Inputs
`preview_order(account_id, command, snapshot)`

## Outputs
Return the eight documented order fields for offline inspection, including the supplied local account ID. Reject sid reuse in any status or scanner in the supplied day snapshot. This pure function neither reserves identities nor enforces historical uniqueness or purchasing power.

## Contract
[Eastmoney file-order specification](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html) and [gateway intent format](../docs/Protocol.md). Offline field mapping only. Never create a file, send a command, access a terminal or claim authorization.

## SQL schema
No SQL.
