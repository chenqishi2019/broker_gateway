# emquant_csv._positions

## Inputs
Iterable of position.csv rows.

## Outputs
Return distinct ordinary mainland long equity positions with int side and string symbol, volume, volume_today, available_now, vwap and market_value. Reject inconsistent quantities.

## Contract
[Eastmoney CSV file orders](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html). Local inspection only.

## SQL schema
No SQL access.
