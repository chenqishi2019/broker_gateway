# emquant_csv._cash

## Inputs
Iterable of normalized cash.csv rows for a single account.

## Outputs
Return a single available/balance/order_frozen/nav mapping as decimal strings. Check spendable and order-frozen funds without using position-occupied frozen.

## Contract
[Eastmoney CSV file orders](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html). Local inspection only.

## SQL schema
No SQL access.
