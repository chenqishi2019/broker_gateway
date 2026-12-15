# test_execution.test_reservations_capability_is_local

## Inputs
Isolated local_engine fixture with a temporary MockBroker, synthetic order reports and a temporary Store.

## Outputs
Check both order_reservations and expiry_verification are runtime-only capabilities on CN simulation.
Limit capability to CN simulation and keep legacy accounts restricted.

## SQL schema
Temporary commands and events tables defined by Store.__init__. Reads command state and result_json and observes event_type, payload_json, seq through Store only.

## Signature
`test_reservations_capability_is_local(local_engine)`
