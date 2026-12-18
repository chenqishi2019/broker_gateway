# test_gmtrade.test_day_activity

## Inputs
`test_day_activity(activity_sdk, monkeypatch)`

## Outputs
Exercise local same-day readback including partial and final orders, original statuses and per-trade fills. Ensure no credentials, account data, login writes or cross-day scope escapes and no changes to regular snapshot.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
