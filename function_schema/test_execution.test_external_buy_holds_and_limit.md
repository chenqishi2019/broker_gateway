# test_execution.test_external_buy_holds_and_limit

## Inputs
Isolated working_engine fixture with a temporary MockBroker, synthetic order reports and a temporary Store.

## Outputs
Use a valid external partial fill with a positive average execution price.
Count untracked broker buys and protect against incomplete freezes and incomplete reports.

## SQL schema
Temporary commands and events tables defined by Store.__init__. Reads command state and result_json and observes event_type, payload_json, seq through Store only.

## Signature
`test_external_buy_holds_and_limit(working_engine)`
