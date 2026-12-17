# gmtrade.GmtradeBroker.__init__

## Inputs
`GmtradeBroker.__init__(self, settings)`

## Outputs
Capture the local simulation ID and token from the environment. Defer checks to the first read so diagnostics and device pairing can run without broker credentials.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
