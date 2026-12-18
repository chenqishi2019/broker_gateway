# gmtrade.GmtradeBroker._read

## Inputs
`GmtradeBroker._read(self, *, activity=False)`

## Outputs
Reject missing credentials and ambiguous IDs. Use a bounded SDK process for a snapshot or an explicit local day activity read, passing the mode only over stdin with credentials.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
