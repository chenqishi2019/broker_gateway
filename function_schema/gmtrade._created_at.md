# gmtrade._created_at

## Inputs
`_created_at(row, day)`

## Outputs
Validate the SDK protobuf creation timestamp and Shanghai date, then return an RFC 3339 UTC timestamp. Missing or invalid times fail closed.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
