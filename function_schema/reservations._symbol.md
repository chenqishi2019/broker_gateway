# reservations._symbol

## Inputs
A raw CN broker symbol or a platform security identifier.

## Outputs
Missing or malformed symbols must fail closed.
Normalized SH or SZ ticker using the existing adapter rules, or GatewayError.

## SQL schema
None.

## Signature
`_symbol(symbol: str)`
