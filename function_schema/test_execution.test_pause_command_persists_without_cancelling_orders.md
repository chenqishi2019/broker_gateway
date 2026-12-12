# test_execution.test_pause_command_persists_without_cancelling_orders

## Inputs
Temporary configured MockBroker and Store, no external services.

## Outputs
Regression assertions for local pause, cumulative cancellation, recovery and binding generation.

## SQL schema
Temporary commands/events tables from Store.__init__; no production access.

## Signature
`test_pause_command_persists_without_cancelling_orders(local_engine)`
