# emquant_preview._limit

## Inputs
`_limit(account_id, command)`

## Outputs
Validate the gateway limit intent for the specified account. Map JoinQuant or SH/SZ symbols and BUY/SELL to SHSE/SZSE and business 1/2, require whole 100-share lots and positive cent price. Use the command ID as sid.

## Contract
[Eastmoney file-order specification](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html) and [gateway intent format](../docs/Protocol.md). Offline field mapping only. Never create a file, send a command, access a terminal or claim authorization.

## SQL schema
No SQL.
