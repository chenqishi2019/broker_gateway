# gmtrade.GmtradeBroker.snapshot

## Inputs
`GmtradeBroker.snapshot(self, policy, history_since=None)`

## Outputs
Require the same read-only simulation identity with no bound run, and same Shanghai day. Return consistent holdings, cash, cumulative day orders and no execution grant.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
