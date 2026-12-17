# gmtrade.GmtradeBroker._read

## Inputs
`GmtradeBroker._read(self)`

## Outputs
Reject missing credentials and ambiguous IDs before loading the SDK. Run the pinned SDK in a time-bounded isolated child working directory, returning only a checked read-only snapshot.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
