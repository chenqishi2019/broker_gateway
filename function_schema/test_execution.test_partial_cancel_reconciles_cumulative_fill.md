# test_execution.test_partial_cancel_reconciles_cumulative_fill

## Inputs
Temporary configured MockBroker and Store, no external services.

## Outputs
Regression assertions for local pause, cumulative cancellation, recovery and binding generation.

## SQL schema
Temporary commands/events tables from Store.__init__; no production access.

## Signature
`test_partial_cancel_reconciles_cumulative_fill(local_engine)`
