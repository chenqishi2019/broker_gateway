# test_execution.test_partial_buy_and_cancel_restore_capacity

## Inputs
Isolated working_engine fixture with a temporary MockBroker, synthetic order reports and a temporary Store.

## Outputs
If a previously observed partial order vanishes from the list, reserve the confirmed remainder in the journal.
Include fallback market value when the broker reports zero.
Count partial residual against cash and total position, preserve daily limit and release only after confirmed cancellation.

## SQL schema
Temporary commands and events tables defined by Store.__init__. Reads command state and result_json and observes event_type, payload_json, seq through Store only.

## Signature
`test_partial_buy_and_cancel_restore_capacity(working_engine)`
