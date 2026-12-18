# emquant_csv._rows

## Inputs
One of the four export names, raw CSV bytes and expected local account ID.

## Outputs
Yield rows keyed by canonical fields after UTF-8/BOM decoding, explicit headers, record width and exact scope checks. Reject empty, malformed and ambiguous tables. Never read files directly.

## Contract
[Eastmoney CSV file orders](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html). Local inspection only.

## SQL schema
No SQL access.
