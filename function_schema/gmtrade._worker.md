# gmtrade._worker

## Inputs
`_worker()`

## Outputs
Receive local credentials and an activity flag over a private pipe. Run SDK queries in this child only. Emit sanitized JSON or a failure code.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
