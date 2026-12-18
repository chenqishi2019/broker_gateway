# gmtrade_probe._deny_network

## Inputs
`_deny_network()`

## Outputs
In the diagnostic child only, load a Linux seccomp filter blocking socket creation, connect and io_uring_setup before importing any gmtrade package. Fail closed if unavailable.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
