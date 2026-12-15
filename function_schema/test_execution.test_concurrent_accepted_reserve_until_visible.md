# test_execution.test_concurrent_accepted_reserve_until_visible

## Inputs
Isolated working_engine fixture with a temporary MockBroker, synthetic order reports and a temporary Store.

## Outputs
Serialize distinct commands, replay duplicates, reserve accepted orders not yet visible and respect broker cash freezes after publication.

## SQL schema
Temporary commands and events tables defined by Store.__init__. Reads command state and result_json and observes event_type, payload_json, seq through Store only.

## Signature
`test_concurrent_accepted_reserve_until_visible(working_engine)`
