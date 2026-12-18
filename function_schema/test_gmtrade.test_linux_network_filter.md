# test_gmtrade.test_linux_network_filter

## Inputs
`test_linux_network_filter()`

## Outputs
On Linux with libseccomp, check blocking of new socket creation in an isolated subprocess only, without attempting to contact any service.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
