# test_tiger_paper.test_sell_capacity

## Inputs
Two different sell commands, a synthetic position and a broker that has not yet included the first ack in working orders.

## Outputs
Verify SELL serialization and reserve unconfirmed availability until the broker reports a terminal outcome. Cost, limit and cash enforced by execution layer.

## SQL schema
No direct SQL.
