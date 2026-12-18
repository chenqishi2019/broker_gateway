# test_emquant_preview.test_cancel_ambiguous

## Inputs
`test_cancel_ambiguous(intents)`

## Outputs
Reject missing, conflicting or duplicated sid and conflicting broker identities and mismatched command references.

## Contract
[Eastmoney file-order specification](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html) and [gateway intent format](../docs/Protocol.md). Offline field mapping only. Never create a file, send a command, access a terminal or claim authorization.

## SQL schema
No SQL.
