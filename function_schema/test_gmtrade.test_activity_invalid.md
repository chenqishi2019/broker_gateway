# test_gmtrade.test_activity_invalid

## Inputs
`test_activity_invalid(activity_sdk, fault)`

## Outputs
Fail on an unavailable execution query, identity or date mismatch, unrecognized event, duplicate, orphan, wrong side, symbol, price, quantity, invalid timestamp or missing execution ID.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
