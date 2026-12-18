# gmtrade.GmtradeBroker._checked_read

## Inputs
`GmtradeBroker._checked_read(self, policy, history_since, *, activity=False)`

## Outputs
Require the same local read-only simulation identity, no bound run, and same Shanghai date before and after the SDK read. Return only checked data for the requested mode.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
