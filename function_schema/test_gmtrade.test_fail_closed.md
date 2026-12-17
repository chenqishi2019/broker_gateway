# test_gmtrade.test_fail_closed

## Inputs
`test_fail_closed(sdk, fault)`

## Outputs
Reject failed status, crossed identities, unsupported funds/futures and unstable reads.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
