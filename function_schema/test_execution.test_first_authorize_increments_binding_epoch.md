# test_execution.test_first_authorize_increments_binding_epoch

## Inputs
Temporary configured MockBroker and Store, no external services.

## Outputs
Regression assertions for local pause, cumulative cancellation, recovery and binding generation.

## SQL schema
Temporary commands/events tables from Store.__init__; no production access.

## Signature
`test_first_authorize_increments_binding_epoch(local_engine)`
