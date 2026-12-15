# test_execution.test_incomplete_fill_recovery

## Inputs
Isolated working_engine and a malformed partial or terminal fill.

## Outputs
Verify unresolved status, preservation of previously confirmed quantities and prices and automatic recovery for the original order and cancellation when valid data arrives.

## SQL schema
Temporary commands and events tables defined by Store.__init__. Read command state and result_json through Store only.

## Signature
`test_incomplete_fill_recovery(working_engine, invalid)`
