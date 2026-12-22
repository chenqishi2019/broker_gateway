# test_renewal.test_renewal_fails_closed
覆盖非模拟、范围降级或变化、多运行歧义、缺少限额、失效配对和未延长的期限。仅读写临时 JSON，没有 SQL。

## Inputs
Synthetic grant, selected simulated failure or identity change.

## Outputs
Reject paused or denied grants, wrong run, changed account, or failed login. Preserve the local authorization.

## SQL schema
No SQL. Test-only JSON files under pytest tmp_path, matching broker_gateway.config.Settings.
