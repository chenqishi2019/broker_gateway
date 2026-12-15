# test_execution.test_unclear_mutation_receipts

## Inputs
Isolated adapter, invalid receipt ID and synthetic matching order.

## Outputs
A malformed acknowledgement stays UNKNOWN until a unique report. A conflicting cancellation receipt remains UNKNOWN until the original order is confirmed terminal.

## SQL schema
Via Store only. commands(command_id, account_ref, state, command_json, result_json) defined by Store.__init__. Tests use temporary Store data only.

## Signature
`test_unclear_mutation_receipts(working_engine, bad_id)`
