# emquant_csv._orders

## Inputs
Iterable of order_status.csv rows.

## Outputs
Return per-order mappings by unique cl_ord_id. Preserve account_id, scan_name, sid, cl_ord_id, order_id, symbol, integer order_type/order_business/status and decimal strings price, volume, filled_volume, filled_vwap, filled_amount. Check original statuses, identity and quantities. No terminal inference from absence.

## Contract
[Eastmoney CSV file orders](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html). Local inspection only.

## SQL schema
No SQL access.
