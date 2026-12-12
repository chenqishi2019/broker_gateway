# test_execution.test_read_interruption_does_not_block_account

## Inputs
Temporary configured MockBroker and Store, no external services.

## Outputs
Regression assertions for local pause, cumulative cancellation, recovery and binding generation.

## SQL schema
Temporary commands/events tables from Store.__init__; no production access.

## Signature
`test_read_interruption_does_not_block_account(local_engine)`
