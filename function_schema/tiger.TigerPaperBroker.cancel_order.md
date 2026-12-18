# tiger.TigerPaperBroker.cancel_order

## Inputs
Bound policy, ledger-verified broker ID and mandatory final lease check.

## Outputs
Request cancellation once, keep reservation pending terminal confirmation.

## SQL schema
No direct SQL.

Require original local placement command and previous result. Reject stale or foreign target before sending.
