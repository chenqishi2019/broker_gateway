# gmtrade.GmtradeBroker.snapshot

## Inputs
`GmtradeBroker.snapshot(self, policy, history_since=None)`

## Outputs
Combine validated simulation identity with the checked cash, positions and cumulative day orders. Exclude execution reports from WSS snapshots.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
