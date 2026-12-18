# emquant_csv._executions

## Inputs
Scoped execution_report.csv rows and validated orders by cl_ord_id.

## Outputs
Return two lists. Only exec_type 15 is a fill. Report code 19 separately. Require matching identifiers, price constraints, exact volume/amount and consistent VWAP. Deduplicate identical execution reports and reject conflicts or incomplete histories.

## Contract
[Eastmoney CSV file orders](https://emquant.18.cn/file-help/doc/file_order/scanner_v2_csv_guide.html). Local inspection only.

## SQL schema
No SQL access.
