# test_execution.test_interrupted_submission_recovers

## Inputs
Isolated adapter with simulated task interruption during write.

## Outputs
Persist UNKNOWN, block automatic replay, recover from an unambiguous matched order.

## SQL schema
Via Store only. commands(command_id, account_ref, state, command_json, result_json) defined by Store.__init__. Tests use temporary Store data only.

## Signature
`test_interrupted_submission_recovers(working_engine)`
