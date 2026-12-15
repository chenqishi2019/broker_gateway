# reservations.validated_fill

## Inputs
CN simulation order report with cumulative shares and average fill price.

## Outputs
Decimal cumulative shares. Raises GatewayError for negative or fractional shares or nonzero shares lacking a finite positive average fill price.

## SQL schema
None.

## Signature
`validated_fill(order: dict)`
