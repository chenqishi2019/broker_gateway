# gmtrade.GmtradeBroker.day_activity

## Inputs
`GmtradeBroker.day_activity(self, policy, history_since=None)`

## Outputs
For the same local read-only simulation policy return as_of, orders (including original statuses and creation times), and matched trade fills. Never return token, account identifiers, raw reports or cross-day history.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
