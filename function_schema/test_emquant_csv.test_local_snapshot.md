# test_emquant_csv.test_local_snapshot

## Inputs
Synthetic CSV including duplicate fill, cancellation and rejected cancellation.

## Outputs
Check cumulative quantities and prices, explicit original status, distinction between rejected cancellation and a fill, and frozen-cash versus occupied-cash fields.

## Contract
[Eastmoney CSV file orders](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html). Local inspection only.

## SQL schema
No SQL access.
