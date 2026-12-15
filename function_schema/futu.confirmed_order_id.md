# futu.confirmed_order_id

## Inputs
Raw order identifier sent by Futu.

## Outputs
Positive numeric broker ID as a string. Missing or malformed IDs raise UnknownOrder.

## SQL schema
No SQL.

## Signature
`confirmed_order_id(value: object)`
