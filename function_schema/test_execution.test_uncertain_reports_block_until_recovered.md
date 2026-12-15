# test_execution.test_uncertain_reports_block_until_recovered

## Inputs
Isolated working_engine fixture with a temporary MockBroker, synthetic order reports and a temporary Store.

## Outputs
Use a valid partially filled order with a finite positive average price.
Reject new orders on missing or ambiguous UNKNOWN outcomes and inconsistent reports until unique reconciliation restores readiness.

## SQL schema
Temporary commands and events tables defined by Store.__init__. Reads command state and result_json and observes event_type, payload_json, seq through Store only.

## Signature
`test_uncertain_reports_block_until_recovered(working_engine)`
