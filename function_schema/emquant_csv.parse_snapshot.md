# emquant_csv.parse_snapshot

## Inputs
files maps exactly cash.csv, position.csv, order_status.csv and execution_report.csv to bytes. account_id is the caller's independently selected local account.

## Outputs
Return local cash, positions, orders, executions and cancel_rejections. Sanitize all failures as GatewayError. This offline inspection establishes neither simulation identity nor account freshness. Never log, upload or trade.

## Contract
[Eastmoney CSV file orders](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html). Local inspection only.

## SQL schema
No SQL access.
