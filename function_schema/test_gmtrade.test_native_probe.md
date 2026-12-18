# test_gmtrade.test_native_probe

## Inputs
`test_native_probe(monkeypatch)`

## Outputs
With a synthetic extension only, reject pure Python substitutes and verify native/protobuf checks and isolation before import, with no network, login or orders.

## Contract
See [Gmtrade](../docs/Gmtrade.md). Simulation reads only. Never expose the token or perform mutations.

## SQL schema
No SQL.
