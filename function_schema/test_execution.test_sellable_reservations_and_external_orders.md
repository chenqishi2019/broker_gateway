# test_execution.test_sellable_reservations_and_external_orders

## Inputs
Isolated working_engine fixture with a temporary MockBroker, synthetic order reports and a temporary Store.

## Outputs
Cover a lagging sellable balance when an external order already covers part of the position.
Protect available shares and exclude unsettled or frozen shares for local, external and missing sell orders.

## SQL schema
Temporary commands and events tables defined by Store.__init__. Reads command state and result_json and observes event_type, payload_json, seq through Store only.

## Signature
`test_sellable_reservations_and_external_orders(working_engine)`
